#!/usr/bin/env python3
"""Step 20: naive bank-assignment baselines vs BA1/BA2 under the SAME exact P=4 folding evaluator.
Evidence class: MODELED (static structure, structural cycles). No decoding outcomes, no FPGA numbers."""
import csv, importlib.util, json, sys, time
from pathlib import Path
import numpy as np

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
spec = importlib.util.spec_from_file_location("bm", ROOT / "results/bank-aware-folding-layout/run_bank_aware_layout.py")
bm = importlib.util.module_from_spec(spec); sys.modules["bm"] = bm; spec.loader.exec_module(bm)
fm, P = bm.fm, bm.P

def fill(order, pick, n):
    """Assign items in `order`; pick(counts,loads,item)->residue among those with capacity left."""
    cap = bm.residue_capacities(n); counts = np.zeros(P, np.int64)
    res = np.full(n, -1, np.int8)
    for it in order:
        avail = [r for r in range(P) if counts[r] < cap[r]]
        r = pick(avail, it); res[it] = r; counts[r] += 1
    assert np.array_equal(np.bincount(res, minlength=P), cap)
    return res

def random_res(n, seed):
    rng = np.random.default_rng(seed); cap = bm.residue_capacities(n)
    pool = np.repeat(np.arange(P, dtype=np.int8), cap); rng.shuffle(pool); return pool

def degree_roundrobin(work):
    order = np.lexsort((np.arange(len(work)), -work)); n = len(work); k = [0]
    def pick(avail, it):
        r = avail[k[0] % len(avail)]; k[0] += 1; return r
    return fill(order, pick, n)

def greedy_load(work):
    order = np.lexsort((np.arange(len(work)), -work)); n = len(work); loads = np.zeros(P)
    def pick(avail, it):
        r = min(avail, key=lambda x: (loads[x], x)); loads[r] += work[it]; return r
    return fill(order, pick, n)

def main():
    t0 = time.perf_counter(); g = bm.load()
    # same co-occurrence objective as BA study, but nothing is written to the old folder
    cg = [c for k in range(g["C"]) for c in fm.chunks(g["edge_fault"][g["H"].indptr[k]:g["H"].indptr[k+1]])]
    rg = [g["edge_fault"][c] for c in fm.chunks(np.arange(g["E"], dtype=np.int64))]
    eg = [c for e in g["variable_edges"] for c in fm.chunks(e)]
    fw = 3.0*bm.pair_matrix(g["V"], cg) + 3.0*bm.pair_matrix(g["V"], rg)
    ew = 5.0*bm.pair_matrix(g["E"], eg)
    fwork = np.asarray(g["H"].sum(axis=0)).ravel().astype(float)*2.0; ework = np.full(g["E"], 2.0)
    eloc = g["fault_part"][g["edge_fault"]]
    recipes = {}
    for s in range(5):
        recipes[f"random_seed{s}"] = (random_res(g["V"], s), random_res(g["E"], 100+s))
    recipes["degree_roundrobin"] = (degree_roundrobin(fwork), degree_roundrobin(ework))
    recipes["greedy_load_balance"] = (greedy_load(fwork), greedy_load(ework))
    for name, bl in (("BA1", 0.0), ("BA2", 0.25)):
        fr,_ = bm.greedy_residues(fw, fwork, g["fault_part"], bl, 0.0)
        er,_ = bm.greedy_residues(ew, ework, eloc, bl, 0.0)
        recipes[name] = (fr, er)
    original, _, _ = fm.layouts(g["H"], g["co"], g["cn"], g["fo"], g["fn"])
    lays = [original] + [bm.bank_layout(n, g, *r) for n, r in recipes.items()]
    rows = []
    for L in lays:
        ph, tot = fm.profile(L, g["check_part"], g["fault_part"])
        bs = bm.layout_bank_stats(L, g, fwork, ework)
        rows.append(dict(variant=L["name"], retry_subsets=tot["retry_subsets"], issued_groups=tot["issued_groups"],
            lane_utilization=tot["mean_lane_utilization"], full_four_lane_fraction=tot["full_4_lane_fraction"],
            structural_cycles=tot["estimated_cycles"],
            max_bank_imbalance=max(bs["fault"]["workload_imbalance"], bs["edge"]["workload_imbalance"])))
        print(rows[-1], flush=True)
    base = rows[0]
    for r in rows:
        r["retry_change_pct_vs_modulo"] = 100*(r["retry_subsets"]/base["retry_subsets"]-1)
        r["cycle_change_pct_vs_modulo"] = 100*(r["structural_cycles"]/base["structural_cycles"]-1)
    with (OUT/"baseline_comparison.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    (OUT/"manifest.json").write_text(json.dumps(dict(evidence="modeled, static structure only", P=P,
        graph=str(bm.GRAPH.relative_to(ROOT)), runtime_s=time.perf_counter()-t0, note="'original' = plain address-modulo-4 of original IDs"), indent=2))
if __name__ == "__main__": main()
