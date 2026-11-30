#!/usr/bin/env python3
"""Step 1: run the archived structural folding model on GARI's graphs.

Reuses, unchanged, the archived service model (results/graph-partitioning-folding-model/
run_folding_layout_comparison.py) and the archived BA2 builders (results/bank-aware-folding-layout/
run_bank_aware_layout.py). The BA2 construction below mirrors banking() in
simulations/parameterized_bb/run.py line for line (fixed BA2 weights 3/3/5, balance 0.25,
locality 0). Nothing outside --output is written.

Evidence class of every number produced here: MODELED structural cycles (software
extrapolation, excludes controller/RNG/cancellation overhead). Not RTL, not FPGA timing.
The 'ideal streaming' column is an analytic bound (sum of ceil(check_degree/P)), not a
GARI measurement.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import platform
import sys
import time
from pathlib import Path

import numpy as np
import scipy
from scipy import sparse

# Archived reference values used as a gate before any new-graph result is trusted.
REFERENCE = {
    ("canonical", "original", 2): (7205045, "testbench folding_original P sweep (Gross, 1 shot)"),
    ("canonical", "original", 4): (4758697, "archived final-software-model-summary"),
    ("canonical", "original", 8): (3198386, "testbench folding_original P sweep (Gross, 1 shot)"),
    ("canonical", "ba2", 4): (4283590, "archived BA2 result"),
    ("canonical", "ba2", 2): (6725893, "14 Sep update, BA2 P sweep (script not identified)"),
    ("canonical", "ba2", 8): (2842924, "14 Sep update, BA2 P sweep (script not identified)"),
}
HARD_GATE = {("canonical", "original", 2), ("canonical", "original", 4), ("canonical", "original", 8)}

# GARI expanded matrix block layout (rows/cols), from graph_manifest.json of gari-same-stim-adapter.
A_CHECKS, B_CHECKS = 792, 936
A_VARS, B_VARS = 7920, 8784


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def configure_folding(fm, p):
    """Same semantics as testbench.configure_folding: make the model's lane histogram P-wide."""
    from collections import defaultdict
    fm.P = p

    def empty(name):
        return dict(phase=name, logical_accesses=0, issued_groups=0, conflict_events=0,
                    retry_subsets=0, lane_hist={str(i): 0 for i in range(1, p + 1)},
                    node_retry=defaultdict(int), partition_logical=[0, 0, 0, 0])

    def finalize(m):
        groups = m["issued_groups"]
        active = sum(int(k) * v for k, v in m["lane_hist"].items())
        m["mean_active_lanes"] = active / groups if groups else 0
        m["mean_lane_utilization"] = m["mean_active_lanes"] / p
        m["full_P_lane_fraction"] = m["lane_hist"][str(p)] / groups if groups else 0
        m.pop("node_retry")
        return m

    fm.empty_phase, fm.finalize = empty, finalize
    return fm


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def clean(h):
    h = h.tocsr()
    h.eliminate_zeros()
    h.data = np.ones_like(h.data, dtype=np.uint8)
    h.sort_indices()
    return h


def load_graphs(cache, wanted):
    canon = clean(sparse.load_npz(cache / "canonical_H.npz"))
    exp = clean(sparse.load_npz(cache / "expanded_H.npz"))
    graphs = {}
    if "canonical" in wanted:
        graphs["canonical"] = canon
    if "expanded" in wanted:
        graphs["expanded"] = exp
    nc = A_CHECKS + B_CHECKS
    nv = A_VARS + B_VARS
    top = exp[:nc]
    if top.nnz and top.indices.max() >= nv:
        raise RuntimeError("Rows of D_X/D_Z reach outside the first 16,704 columns: block layout assumption false")
    dxz = clean(top[:, :nv])
    if dxz.nnz != top.nnz:
        raise RuntimeError("D_XZ slice dropped entries")
    if "dxz" in wanted:
        graphs["dxz"] = dxz
    if "dx" in wanted:
        dx = clean(exp[:A_CHECKS, :A_VARS])
        if dx.nnz != exp[:A_CHECKS].nnz:
            raise RuntimeError("D_X slice dropped entries")
        graphs["dx"] = dx
    if "dz" in wanted:
        dz = clean(exp[A_CHECKS:nc, A_VARS:nv])
        if dz.nnz != exp[A_CHECKS:nc].nnz:
            raise RuntimeError("D_Z slice dropped entries")
        graphs["dz"] = dz
    return graphs


def graph_stats(h):
    rd = np.diff(h.indptr)
    cd = np.diff(h.tocsc().indptr)
    return dict(checks=h.shape[0], variables=h.shape[1], edges=int(h.nnz),
                max_check_degree=int(rd.max()), mean_check_degree=float(rd.mean()),
                max_var_degree=int(cd.max()), min_var_degree=int(cd.min()))


def original_layout(h, fm):
    ec, ev, ve = fm.original_edge_tables(h)
    return dict(name="original", check_order=np.arange(h.shape[0]), fault_order=np.arange(h.shape[1]),
                check_edges=[np.arange(h.indptr[c], h.indptr[c + 1]) for c in range(h.shape[0])],
                variable_edges=ve, edge_fault=ev, edge_check=ec), (ec, ev, ve)


def ba2_layout(h, ba, fm, tables):
    """Mirror of simulations/parameterized_bb/run.py banking(), BA2 branch only."""
    ec, ev, ve = tables
    g = dict(C=h.shape[0], V=h.shape[1], E=h.nnz, H=h, edge_check=ec, edge_fault=ev, variable_edges=ve)
    conv = [chunk for c in range(g["C"]) for chunk in fm.chunks(ev[h.indptr[c]:h.indptr[c + 1]])]
    relay = [ev[chunk] for chunk in fm.chunks(np.arange(g["E"]))]
    edges = [chunk for v in ve for chunk in fm.chunks(v)]
    fw = (3 * ba.pair_matrix(g["V"], conv) + 3 * ba.pair_matrix(g["V"], relay)).tocsr()
    ew = (5 * ba.pair_matrix(g["E"], edges)).tocsr()
    fr, _ = ba.greedy_residues(fw, np.asarray(h.sum(axis=0)).ravel() * 2, np.zeros(g["V"], np.int8), .25, 0.)
    er, _ = ba.greedy_residues(ew, np.full(g["E"], 2.), np.zeros(g["E"], np.int8), .25, 0.)
    return ba.bank_layout("ba2", g, fr, er)


def summarize(name, layout_name, p, h, phases, total, wall):
    rv = phases["variable"]["retry_subsets"] // 2
    rc = phases["convergence"]["retry_subsets"]
    rr = phases["relay_init"]["retry_subsets"]
    retry_cycles = 5 * rv + 3 * rc + 3 * rr
    cycles = int(total["estimated_cycles"])
    deg = np.diff(h.indptr)
    ideal = int(np.sum(-(-deg // p)))
    row = dict(graph=name, P=p, layout=layout_name, **graph_stats(h),
               total_cycles=cycles,
               check_cycles=int(phases["check"]["estimated_cycles"]),
               variable_cycles=int(phases["variable"]["estimated_cycles"]),
               convergence_cycles=int(phases["convergence"]["estimated_cycles"]),
               relay_init_cycles=int(phases["relay_init"]["estimated_cycles"]),
               retry_subsets=int(total["retry_subsets"]), retry_cycles=int(retry_cycles),
               retry_cycle_share=retry_cycles / cycles,
               mean_lane_occupancy=float(total["mean_lane_utilization"]),
               ideal_stream_cycles_one_pass=ideal, cycles_over_ideal_stream=cycles / ideal if ideal else None,
               wall_seconds=round(wall, 1))
    ref = REFERENCE.get((name, layout_name, p))
    row["reference_value"] = ref[0] if ref else ""
    row["reference_source"] = ref[1] if ref else ""
    row["matches_reference"] = (cycles == ref[0]) if ref else ""
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2],
                    help="project directory (contains results/, graphs/)")
    ap.add_argument("--output", type=Path, required=True, help="fresh directory; must not exist")
    ap.add_argument("--graphs", default="canonical,expanded,dxz")
    ap.add_argument("--P", default="2,4,8")
    ap.add_argument("--layouts", default="original,ba2")
    a = ap.parse_args()
    root = a.root.resolve()
    if a.output.exists():
        sys.exit(f"refusing to write into existing directory: {a.output}")
    a.output.mkdir(parents=True)
    cache = root / "results/gari-same-stim-adapter/graph_cache"
    wanted = [x for x in a.graphs.split(",") if x]
    graphs = load_graphs(cache, wanted)
    rows, t0 = [], time.perf_counter()
    csv_path = a.output / "folding_on_gari_graphs.csv"

    for name in wanted:
        h = graphs[name]
        print(f"[{name}] {graph_stats(h)}", flush=True)
        for p in [int(x) for x in a.P.split(",")]:
            ba = load_module(f"ba_{name}_{p}", root / "results/bank-aware-folding-layout/run_bank_aware_layout.py")
            ba.P = p
            fm = configure_folding(ba.fm, p)
            orig, tables = original_layout(h, fm)
            for lname in a.layouts.split(","):
                t = time.perf_counter()
                layout = orig if lname == "original" else ba2_layout(h, ba, fm, tables)
                phases, total = fm.profile(layout, np.zeros(h.shape[0], int), np.zeros(h.shape[1], int))
                row = summarize(name, lname, p, h, phases, total, time.perf_counter() - t)
                rows.append(row)
                print(f"  P={p} {lname:8s} cycles={row['total_cycles']:,} retry_share={row['retry_cycle_share']:.3f} "
                      f"ref={row['reference_value']} match={row['matches_reference']} ({row['wall_seconds']}s)", flush=True)
                with csv_path.open("w", newline="") as f:
                    w = csv.DictWriter(f, fieldnames=list(rows[0]))
                    w.writeheader()
                    w.writerows(rows)
                if (name, lname, p) in HARD_GATE and row["matches_reference"] is False:
                    sys.exit(f"GATE FAILED: {name}/{lname}/P={p} gave {row['total_cycles']}, archived {row['reference_value']}")

    prov = dict(command=" ".join(sys.argv), python=platform.python_version(), numpy=np.__version__,
                scipy=scipy.__version__, wall_seconds=round(time.perf_counter() - t0, 1),
                inputs={p.name: sha(p) for p in sorted(cache.glob("*.npz"))},
                code={q: sha(root / q) for q in (
                    "results/graph-partitioning-folding-model/run_folding_layout_comparison.py",
                    "results/bank-aware-folding-layout/run_bank_aware_layout.py")},
                evidence_class="MODELED structural cycles; not RTL/FPGA; excludes controller/RNG/cancellation overhead")
    (a.output / "provenance.json").write_text(json.dumps(prov, indent=2) + "\n")
    print("done", prov["wall_seconds"], "s", flush=True)


if __name__ == "__main__":
    main()
