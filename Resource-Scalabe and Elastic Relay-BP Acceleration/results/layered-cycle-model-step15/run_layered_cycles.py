#!/usr/bin/env python3
"""Step 15: MODELED cycle cost of a GARI-style LAYERED Relay-BP engine on the Gross canonical graph, combined with the MEASURED-SOFTWARE
layered iteration counts from step 14 (alpha=28/32). Nothing here is RTL or synthesized.
Engine model: W edge lanes; variable beliefs L live in W banks (bank per variable, chosen by greedy co-access coloring); per-check mu is stored
contiguously (wide-word, no conflicts). Check c costs max(ceil(d/W), max bank occupancy among its variables) cycles. A layered schedule has a
read-after-write hazard: check i may start reading only after the latest earlier check sharing a variable has written back (Lat cycles after its reads end).
Per-iteration extras: V-pass for the relay blend (ceil(V/W)); optional syndrome sweep (ceil(E/W)) and optional full L recompute sweep (ceil(E/W)).
Usage: python run_layered_cycles.py <outdir> <ROOT of project>
"""
import sys, math
from pathlib import Path
import numpy as np, pandas as pd
from scipy import sparse
OUT = Path(sys.argv[1]); ROOT = Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
H = sparse.load_npz(ROOT / "results/gari-same-stim-adapter/graph_cache/canonical_H.npz").tocsr(); C, V = H.shape; E = H.nnz
dc = np.diff(H.indptr)
A = (H @ H.T).tocsr(); A.setdiag(0); A.eliminate_zeros(); A = A.astype(bool).toarray()   # check-check conflict (share a variable)
print("C", C, "V", V, "E", E, "mean deg", dc.mean(), "conflict density", A.mean())
def assign_banks(W):
    bank = -np.ones(V, np.int64); load = np.zeros(W, np.int64)
    for c in range(C):
        vs = H.indices[H.indptr[c]:H.indptr[c + 1]]; used = np.zeros(W, np.int64)
        for v in vs:
            if bank[v] >= 0: used[bank[v]] += 1
        for v in vs:
            if bank[v] < 0:
                b = int(np.lexsort((load, used))[0]); bank[v] = b; used[b] += 1; load[b] += 1
    return bank
def check_cycles(bank, W):
    cyc = np.empty(C, np.int64)
    for c in range(C):
        vs = H.indices[H.indptr[c]:H.indptr[c + 1]]
        cyc[c] = max(math.ceil(len(vs) / W), np.bincount(bank[vs], minlength=W).max())
    return cyc
def reorder(cyc, Lat):
    # greedy: pick next check with no conflict with checks issued in the last Lat cycles; otherwise the one whose latest conflict is oldest
    order = []; remaining = list(range(C)); issue_end = {}; t = 0
    while remaining:
        best = None; bestwait = None
        for idx, c in enumerate(remaining[:400]):
            wait = max([issue_end[j] + Lat - t for j in order[-40:] if A[c, j]] + [0])
            if best is None or wait < bestwait: best, bestwait = idx, wait
            if wait == 0: break
        c = remaining.pop(best); t += bestwait; order.append(c); issue_end[c] = t + cyc[c]; t += cyc[c]
    return order
def sweep(order, cyc, Lat):
    t = 0; end = {}
    for c in order:
        w = max([end[j] + Lat - t for j in end if A[c, j] and end[j] + Lat > t] + [0]); t += w; end[c] = t + cyc[c]; t += cyc[c]
    return t + Lat
rows = []
for W in (16, 32, 64, 128, 256):
    bank = assign_banks(W); cyc = check_cycles(bank, W); ideal = int(sum(math.ceil(d / W) for d in dc))
    for Lat in (4, 8, 16):
        od = reorder(cyc, Lat); nat = sweep(list(range(C)), cyc, Lat); ro = sweep(od, cyc, Lat)
        np.save(OUT / f'order_W{W}_Lat{Lat}.npy', np.array(od))
        vpass = math.ceil(V / W); synd = math.ceil(E / W); recomp = math.ceil(E / W)
        for scen, base, extra in (("optimistic: reordered, fused syndrome, incremental L", ro, vpass),
                                  ("middle: reordered, + syndrome sweep", ro, vpass + synd),
                                  ("conservative: natural order, + syndrome sweep + L recompute", nat, vpass + synd + recomp)):
            rows.append(dict(W=W, Lat=Lat, scenario=scen, ideal_check_cycles=ideal, bank_check_cycles=int(cyc.sum()), natural_order_sweep=nat, reordered_sweep=ro,
                             extras=extra, cycles_per_iter=base + extra))
    print(W, rows[-1], flush=True)
it = pd.DataFrame(rows); it.to_csv(OUT / "cycles_per_iteration.csv", index=False)
# decode cycles from the measured layered iteration counts (step 14)
L = pd.read_csv(Path(sys.argv[3]))
g = {}
for (ss, sh), d in L.groupby(["sample_seed", "shot"]):
    g[(ss, sh)] = d.sort_values("engine")
def decode(n, col_it="lay_iterations", col_ok="lay_converged", col_leg="lay_legs"):
    out = []
    for k, d in g.items():
        d = d.iloc[:n]; ok = d[d[col_ok] == 1]; r = ok.loc[ok[col_it].idxmin()] if len(ok) else d.loc[d[col_it].idxmax()]
        out.append((r[col_it], r[col_leg], int(len(ok) > 0)))
    return np.array(out)
res = []
for n in (1, 2):
    x = decode(n)
    print("N", n, "converged", x[:, 2].sum(), "mean iters", x[:, 0].mean(), "median", np.median(x[:, 0]), "p99", np.percentile(x[:, 0], 99), "max", x[:, 0].max())
    for _, r in it.iterrows():
        cyc = x[:, 0] * r.cycles_per_iter + x[:, 1] * math.ceil(V / r.W)
        res.append(dict(N=n, W=r.W, Lat=r.Lat, scenario=r.scenario, cycles_per_iter=r.cycles_per_iter, converged=int(x[:, 2].sum()), mean_iters=x[:, 0].mean(), median_iters=float(np.median(x[:, 0])),
                        mean_cycles=cyc.mean(), median_cycles=float(np.median(cyc)), p99_cycles=float(np.percentile(cyc, 99)), max_cycles=cyc.max()))
pd.DataFrame(res).to_csv(OUT / "cycles_per_decode.csv", index=False)
