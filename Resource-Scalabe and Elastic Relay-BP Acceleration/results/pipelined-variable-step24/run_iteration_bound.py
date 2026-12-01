#!/usr/bin/env python3
"""Step 24b: single-request-channel LOWER BOUND for a whole iteration (MODELED). Every fabric request occupies the channel for one cycle, so
cycles >= number of requests (issued groups, retries included), whatever the controller design. Check/convergence bounds use the existing profile's group counts."""
import importlib.util, sys, csv
from pathlib import Path
import numpy as np
OUT = Path(__file__).resolve().parent; ROOT = OUT.parents[1]
sys.path.insert(0, str(OUT))
import run_pipelined_model as pm
bm, fm = pm.bm, pm.fm
g = bm.load()
cg = [c for k in range(g["C"]) for c in fm.chunks(g["edge_fault"][g["H"].indptr[k]:g["H"].indptr[k+1]])]
rg = [g["edge_fault"][c] for c in fm.chunks(np.arange(g["E"], dtype=np.int64))]
eg = [c for e in g["variable_edges"] for c in fm.chunks(e)]
fw = 3.0*bm.pair_matrix(g["V"], cg) + 3.0*bm.pair_matrix(g["V"], rg); ew = 5.0*bm.pair_matrix(g["E"], eg)
fwork = np.asarray(g["H"].sum(axis=0)).ravel().astype(float)*2.0; ework = np.full(g["E"], 2.0); eloc = g["fault_part"][g["edge_fault"]]
fr,_ = bm.greedy_residues(fw, fwork, g["fault_part"], 0.25, 0.0); er,_ = bm.greedy_residues(ew, ework, eloc, 0.25, 0.0)
original, _, _ = fm.layouts(g["H"], g["co"], g["cn"], g["fo"], g["fn"])
rows = []
for L in (original, bm.bank_layout("BA2", g, fr, er)):
    ph, tot = fm.profile(L, g["check_part"], g["fault_part"])
    per_var = [pm.subsets_per_chunk(e) for e in L["variable_edges"]]
    var_bound = sum(6 + len(s) + 2*sum(s) for s in per_var)
    base = {k: ph[k]["estimated_cycles"] for k in ("check", "variable", "convergence")}
    bound = dict(check=ph["check"]["issued_groups"], variable=var_bound, convergence=ph["convergence"]["issued_groups"])
    r = dict(layout=L["name"], **{f"{k}_baseline": base[k] for k in base}, **{f"{k}_bound": bound[k] for k in bound},
             iter_baseline=sum(base.values()), iter_bound=sum(bound.values()))
    r["iter_bound_saving_pct"] = round(100*(1 - r["iter_bound"]/r["iter_baseline"]), 1); r["iter_bound_speedup"] = round(r["iter_baseline"]/r["iter_bound"], 2)
    rows.append(r); print(r, flush=True)
with (OUT/"iteration_channel_bound.csv").open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
