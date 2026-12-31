#!/usr/bin/env python3
"""P sweep (2,4,8,16) of bank-assignment (folding) heuristics compared under the SAME exact folding evaluator (reconfigured per P) as
results/heuristic-baselines. New here: the greedy colouring ORDER is varied, following the heuristic families
analysed in Ravi and Lloyd (1993): max-degree first (BA1), min-degree first, smallest-last, DSATUR, random.
Evidence class: MODELED (static structure, structural cycles). No decoding outcomes, no FPGA numbers."""
import csv, heapq, importlib.util, json, sys, time
from pathlib import Path
import numpy as np

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
spec = importlib.util.spec_from_file_location("bm", ROOT / "results/bank-aware-folding-layout/run_bank_aware_layout.py")
bm = importlib.util.module_from_spec(spec); sys.modules["bm"] = bm; spec.loader.exec_module(bm)
fm = bm.fm

def order_maxdeg(g):
    d = np.asarray(g.sum(axis=1)).ravel(); return np.lexsort((np.arange(len(d)), -d))
def order_mindeg(g):
    d = np.asarray(g.sum(axis=1)).ravel(); return np.lexsort((np.arange(len(d)), d))
def order_random(g, seed=0):
    return np.random.default_rng(seed).permutation(g.shape[0])
def order_smallest_last(g):
    """Degeneracy order: repeatedly remove a least-degree vertex; colour in reverse removal order."""
    n = g.shape[0]; deg = np.diff(g.indptr).astype(np.int64); alive = np.ones(n, bool)
    heap = [(int(deg[i]), i) for i in range(n)]; heapq.heapify(heap); removed = []
    while heap:
        d, v = heapq.heappop(heap)
        if not alive[v] or d != deg[v]: continue
        alive[v] = False; removed.append(v)
        for u in g.indices[g.indptr[v]:g.indptr[v+1]]:
            if alive[u]: deg[u] -= 1; heapq.heappush(heap, (int(deg[u]), int(u)))
    return np.array(removed[::-1], dtype=np.int64)

def colour(graph, work, order=None, dsatur=False, balance_lambda=0.0):
    """Same cost rule as bm.greedy_residues (weighted conflicts, exact residue capacities); order is a parameter.
    dsatur=True picks the next item dynamically by (distinct residues seen among coloured neighbours, degree)."""
    n = graph.shape[0]; capacities = bm.residue_capacities(n)
    degree = np.asarray(graph.sum(axis=1)).ravel()
    counts = np.zeros(bm.P, np.int64); loads = np.zeros(bm.P); assignment = np.full(n, -1, np.int8)
    target_work = max(float(work.sum()) / bm.P, 1.0); conflict_scale = max(float(degree.mean()), 1.0)
    def place(item):
        s, e = graph.indptr[item], graph.indptr[item+1]; nb, w = graph.indices[s:e], graph.data[s:e]
        a = assignment[nb]; conflict = np.bincount(a[a >= 0], weights=w[a >= 0], minlength=bm.P)
        ch = [(float(conflict[r] + balance_lambda*conflict_scale*((loads[r]+work[item])/target_work)), int(counts[r]), r)
              for r in range(bm.P) if counts[r] < capacities[r]]
        _, _, r = min(ch); assignment[item] = r; counts[r] += 1; loads[r] += work[item]; return nb
    if not dsatur:
        for it in order: place(int(it))
    else:
        seen = [set() for _ in range(n)]; done = np.zeros(n, bool)
        heap = [(0, -int(degree[i]), i) for i in range(n)]; heapq.heapify(heap)
        while heap:
            s, nd, v = heapq.heappop(heap)
            if done[v] or -s != len(seen[v]): continue
            done[v] = True; nb = place(v)
            for u in nb:
                if not done[u] and assignment[v] not in seen[u]:
                    seen[u].add(int(assignment[v])); heapq.heappush(heap, (-len(seen[u]), -int(degree[u]), int(u)))
    if not np.array_equal(np.bincount(assignment, minlength=bm.P), capacities): raise RuntimeError("capacity")
    return assignment

def main():
    import importlib
    t0 = time.perf_counter(); g = bm.load()
    sweep = importlib.util.spec_from_file_location("sw", ROOT / "results/folding-factor-sweep/run_p_sweep.py")
    sw = importlib.util.module_from_spec(sweep); sweep.loader.exec_module(sw); sw.ba = bm; sw.fm = fm   # reuse its exact configure(P), applied to THIS module's evaluator
    rows = []
    for Pv in (2, 4, 8, 16):
        sw.configure(Pv); bm.P = fm.P = Pv
        cg = [c for k in range(g["C"]) for c in fm.chunks(g["edge_fault"][g["H"].indptr[k]:g["H"].indptr[k+1]])]
        rg = [g["edge_fault"][c] for c in fm.chunks(np.arange(g["E"], dtype=np.int64))]
        eg = [c for e in g["variable_edges"] for c in fm.chunks(e)]
        fw = 3.0*bm.pair_matrix(g["V"], cg) + 3.0*bm.pair_matrix(g["V"], rg)
        ew = 5.0*bm.pair_matrix(g["E"], eg)
        fwork = np.asarray(g["H"].sum(axis=0)).ravel().astype(float)*2.0; ework = np.full(g["E"], 2.0)
        rules = {"maxdeg_first(BA1)": lambda G, w: colour(G, w, order_maxdeg(G)),
                 "mindeg_first": lambda G, w: colour(G, w, order_mindeg(G)),
                 "smallest_last": lambda G, w: colour(G, w, order_smallest_last(G)),
                 "dsatur": lambda G, w: colour(G, w, dsatur=True),
                 "random_order_seed0": lambda G, w: colour(G, w, order_random(G, 0))}
        recipes = {n: (fn(fw, fwork), fn(ew, ework)) for n, fn in rules.items()}
        original, _, _ = fm.layouts(g["H"], g["co"], g["cn"], g["fo"], g["fn"])
        lays = [original] + [bm.bank_layout(n, g, *r) for n, r in recipes.items()]
        base = None
        for L in lays:
            ph, tot = fm.profile(L, g["check_part"], g["fault_part"])
            r = dict(P=Pv, variant=L["name"], retry_subsets=tot["retry_subsets"], issued_groups=tot["issued_groups"],
                     lane_utilization=tot["mean_lane_utilization"], structural_cycles=tot["estimated_cycles"])
            if base is None: base = r
            r["retry_change_pct_vs_modulo"] = 100*(r["retry_subsets"]/base["retry_subsets"]-1)
            r["cycle_change_pct_vs_modulo"] = 100*(r["structural_cycles"]/base["structural_cycles"]-1)
            rows.append(r); print(r, flush=True)
    with (OUT/"ordering_comparison_P_sweep.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    (OUT/"manifest_P_sweep.json").write_text(json.dumps(dict(evidence="modeled, static structure only", P_values=[2,4,8,16],
        graph=str(bm.GRAPH.relative_to(ROOT)), runtime_s=time.perf_counter()-t0), indent=2))
if __name__ == "__main__": main()
