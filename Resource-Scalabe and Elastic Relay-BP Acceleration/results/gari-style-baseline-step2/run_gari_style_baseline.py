#!/usr/bin/env python3
"""Step 2: GARI-style serial-layered baseline inside the structural folding cost model.

MODELED cycles only (software extrapolation). Not RTL, not FPGA timing, not a GARI measurement.

Model (a modeling choice made here; GARI's paper gives the architecture, not this exact cost rule):
  * Checks are processed one after another in matrix order (serial layered schedule).
  * For each check, its variables are read in chunks of P. Variable LLRs live in memory banks;
    chunk members that fall in the same bank are served in extra cycles (same stable
    first-wins retry rule as the archived model: cycles per chunk = max bank multiplicity).
  * Write-back of the check's updated LLRs overlaps the next check's reads (the GARI paper says its
    value memories read one check while writing a previously processed one), so it adds no cycles.
  * Check-to-variable messages sit in a FIFO and never conflict.
  * Cycles per iteration = sum over checks of conflict-split chunks. First iteration adds the
    10-cycle pipeline fill reported in the GARI paper (10 + 1728*i).
Omitted: GARI's U/V unit, crossbar routing overhead, pipeline hazards, D_X/D_Z alternation effects.

Sanity gate: with a conflict-free memory assignment and at least max-check-degree lanes every check
costs exactly one cycle, so D_X+D_Z must come to 1,728 (the GARI paper's cycles per iteration).
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import platform
import sys
import time
from pathlib import Path

import numpy as np
import scipy
from scipy import sparse

HERE = Path(__file__).resolve().parent
PIPELINE_FILL = 10
# Paper-reported (GARI FPGA architecture paper, Sec. IV-H); different circuit (p=0.002) than this graph.
PAPER_TILES, PAPER_MAX_LOAD = 45, {"dx": 345, "dz": 286}


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check_variable_lists(h):
    return [h.indices[h.indptr[c]:h.indptr[c + 1]] for c in range(h.shape[0])]


def cycles_per_check(h, bank_of_var, p):
    """Sum over chunks of P variables of the max bank multiplicity (= number of conflict-split subsets)."""
    out = np.empty(h.shape[0], np.int64)
    for c, vs in enumerate(check_variable_lists(h)):
        n = 0
        for s in range(0, len(vs), p):
            n += int(np.bincount(bank_of_var[vs[s:s + p]]).max())
        out[c] = n
    return out


def greedy_modulo_banks(h, p, ba):
    """BA-style greedy colouring of variables that share a chunk, with exact modulo-P capacities."""
    groups = [vs[s:s + p] for vs in check_variable_lists(h) for s in range(0, len(vs), p)]
    graph = ba.pair_matrix(h.shape[1], groups).tocsr()
    work = np.diff(h.tocsc().indptr).astype(np.float64)
    ba.P = p
    residues, _ = ba.greedy_residues(graph, work, np.zeros(h.shape[1], np.int8), .25, 0.)
    old_to_new, _ = ba.permutation_from_residues(residues)
    banks = old_to_new % p
    if not np.array_equal(banks, residues):
        raise RuntimeError("address modulo mismatch")
    return banks


def conflict_graph(h):
    a = (h.T.astype(np.int32) @ h.astype(np.int32)).tocsr()
    a.setdiag(0)
    a.eliminate_zeros()
    return a


def colour(h, m=None):
    """Greedy colouring of 'share a check' conflicts. m=None: first-fit, unlimited colours.
    m=int: least-loaded allowed colour among m memories; stops at the first variable with none."""
    a = conflict_graph(h)
    v = h.shape[1]
    order = np.lexsort((np.arange(v), -np.diff(a.indptr)))
    col = np.full(v, -1, np.int64)
    loads = np.zeros(m if m else 1, np.int64)
    for item in order:
        used = set(col[a.indices[a.indptr[item]:a.indptr[item + 1]]].tolist())
        if m is None:
            k = 0
            while k in used:
                k += 1
            if k >= len(loads):
                loads = np.concatenate([loads, np.zeros(k + 1 - len(loads), np.int64)])
        else:
            allowed = [k for k in range(m) if k not in used]
            if not allowed:
                return dict(success=False, placed=int((col >= 0).sum()), banks=None)
            k = min(allowed, key=lambda x: (loads[x], x))
        col[item] = k
        loads[k] += 1
    return dict(success=True, colours=int((loads > 0).sum()), max_load=int(loads.max()),
                min_load=int(loads[loads > 0].min()), banks=col)


def rebalance(h, banks, m, passes=60):
    """Start from a valid colouring; move variables to lighter memories while staying conflict-free."""
    a = conflict_graph(h)
    col = banks.copy()
    loads = np.bincount(col, minlength=m).astype(np.int64)
    for _ in range(passes):
        moved = 0
        for item in np.argsort(-loads[col], kind="stable"):
            cur = col[item]
            nb = set(col[a.indices[a.indptr[item]:a.indptr[item + 1]]].tolist())
            best = min((k for k in range(m) if k not in nb and k != cur), key=lambda k: (loads[k], k), default=None)
            if best is not None and loads[best] + 1 < loads[cur]:
                loads[cur] -= 1
                loads[best] += 1
                col[item] = best
                moved += 1
        if not moved:
            break
    r = a.tocoo()
    if int((col[r.row] == col[r.col]).sum()):
        raise RuntimeError("rebalanced colouring has a conflict")
    return dict(success=True, max_load=int(loads.max()), min_load=int(loads[loads > 0].min()),
                colours=int((loads > 0).sum()), banks=col)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=HERE.parents[1], help="project directory")
    ap.add_argument("--output", type=Path, required=True, help="fresh directory; must not exist")
    ap.add_argument("--step1-csv", type=Path, default=HERE.parent / "gari-folding-comparison-step1/folding_on_gari_graphs.csv")
    ap.add_argument("--P", default="2,4,8")
    a = ap.parse_args()
    if a.output.exists():
        sys.exit(f"refusing to write into existing directory: {a.output}")
    a.output.mkdir(parents=True)
    root = a.root.resolve()
    s1 = load_module("step1", HERE.parent / "gari-folding-comparison-step1/run_folding_on_gari_graphs.py")
    cache = root / "results/gari-same-stim-adapter/graph_cache"
    graphs = s1.load_graphs(cache, ["dx", "dz", "dxz"])
    flooding = {}
    if a.step1_csv.exists():
        for r in csv.DictReader(a.step1_csv.open()):
            flooding[(r["graph"], int(r["P"]), r["layout"])] = int(r["total_cycles"])
    t0 = time.perf_counter()

    # ---- sanity gate: conflict-free colouring + enough lanes => exactly one cycle per check ----
    gate = {}
    for name, h in graphs.items():
        c = colour(h)
        lanes = max(c["colours"], int(np.diff(h.indptr).max()))
        n = int(cycles_per_check(h, c["banks"], lanes).sum())
        gate[name] = dict(first_fit_colours=c["colours"], lanes=lanes, cycles=n, checks=h.shape[0])
        if n != h.shape[0]:
            sys.exit(f"GATE FAILED {name}: {n} cycles for {h.shape[0]} checks")
    print("gate (conflict-free => 1 cycle/check):", gate, flush=True)
    if gate["dxz"]["cycles"] != 1728:
        sys.exit("GATE FAILED: D_X+D_Z is not 1,728 checks")

    # ---- baseline sweep ----
    rows = []
    for name, h in graphs.items():
        deg = np.diff(h.indptr)
        for p in [int(x) for x in a.P.split(",")]:
            ba = load_module(f"ba_{name}_{p}", root / "results/bank-aware-folding-layout/run_bank_aware_layout.py")
            ba.P = p
            fm = s1.configure_folding(ba.fm, p)
            layouts = {"original": np.arange(h.shape[1]) % p, "greedy": greedy_modulo_banks(h, p, ba)}
            ideal = int(np.sum(-(-deg // p)))
            for lname, banks in layouts.items():
                pc = cycles_per_check(h, banks, p)
                # cross-check the chunk rule against the archived model's retry routine
                for c in range(0, h.shape[0], max(1, h.shape[0] // 60)):
                    vs = check_variable_lists(h)[c]
                    ref = sum(len(fm.stable_bank_subsets(np.asarray(banks[vs[s:s + p]]))) for s in range(0, len(vs), p))
                    if ref != pc[c]:
                        sys.exit(f"chunk rule disagrees with archived retry routine at check {c}")
                cyc = int(pc.sum())
                fl = flooding.get((name, p, "ba2"))
                rows.append(dict(graph=name, P=p, layout=lname, checks=h.shape[0], cycles_per_iteration=cyc,
                                 first_iteration_cycles=cyc + PIPELINE_FILL, ideal_no_conflict=ideal,
                                 conflict_overhead_percent=100 * (cyc / ideal - 1),
                                 flooding_ba2_cycles_step1=fl if fl else "",
                                 flooding_over_layered=(fl / cyc) if fl else ""))
                print(f"  {name} P={p} {lname:8s} cycles/iter={cyc:,} ideal={ideal:,} (+{rows[-1]['conflict_overhead_percent']:.1f}%)"
                      f"  flooding/layered={rows[-1]['flooding_over_layered'] if fl else 'n/a'}", flush=True)
    with (a.output / "gari_style_baseline.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    # ---- memory-assignment benchmark (what conflict-free needs) ----
    mem = []
    for name in ("dx", "dz"):
        h = graphs[name]
        v, dmax = h.shape[1], int(np.diff(h.indptr).max())
        ff = colour(h)
        mem.append(dict(graph=name, method="first_fit_unlimited", memories=ff["colours"], success=True,
                        max_load=ff["max_load"], min_load=ff["min_load"], ideal_load=-(-v // ff["colours"]),
                        lower_bound_memories=dmax, paper_memories=PAPER_TILES, paper_max_load=PAPER_MAX_LOAD[name]))
        for m in (35, 40, 45):
            r = colour(h, m)
            mem.append(dict(graph=name, method="least_loaded_greedy", memories=m, success=r["success"],
                            max_load=r.get("max_load", ""), min_load=r.get("min_load", ""), ideal_load=-(-v // m),
                            lower_bound_memories=dmax, paper_memories=PAPER_TILES, paper_max_load=PAPER_MAX_LOAD[name]))
        for m in (ff["colours"], 45):
            r = rebalance(h, ff["banks"], m)
            nb = cycles_per_check(h, r["banks"], max(m, dmax))
            if int(nb.sum()) != h.shape[0]:
                sys.exit(f"rebalanced {name} M={m} is not one cycle per check")
            mem.append(dict(graph=name, method="first_fit_then_local_balance", memories=m, success=True,
                            max_load=r["max_load"], min_load=r["min_load"], ideal_load=-(-v // m),
                            lower_bound_memories=dmax, paper_memories=PAPER_TILES, paper_max_load=PAPER_MAX_LOAD[name]))
    with (a.output / "memory_assignment.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(mem[0]))
        w.writeheader()
        w.writerows(mem)
    for r in mem:
        print("  mem", r, flush=True)

    prov = dict(command=" ".join(sys.argv), python=platform.python_version(), numpy=np.__version__,
                scipy=scipy.__version__, wall_seconds=round(time.perf_counter() - t0, 1), sanity_gate=gate,
                evidence_class="MODELED cycles; analytic cost rule chosen in this script; not RTL/FPGA/GARI measurement")
    (a.output / "provenance.json").write_text(json.dumps(prov, indent=2) + "\n")
    print("done", prov["wall_seconds"], "s", flush=True)


if __name__ == "__main__":
    main()
