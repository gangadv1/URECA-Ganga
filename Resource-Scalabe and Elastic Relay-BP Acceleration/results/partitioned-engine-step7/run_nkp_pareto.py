#!/usr/bin/env python3
"""Step 7c: joint N x K x P grid (MODELED cycles; N,K,P result-preserving schedule choices), Pareto on total lanes N*K*P.
Per-iteration and per-leg cycles come from the step-7 partition model (METIS parts, BA2 retry factors, 14 cycles/fault = current RTL).
Iterations/legs per trajectory are the archived MEASURED-SOFTWARE values (128 frozen shots). Link bandwidth W in messages/cycle/part."""
import argparse, importlib.util, sys
from pathlib import Path
import numpy as np, pandas as pd
from scipy import sparse
HERE = Path(__file__).resolve().parent
sp = importlib.util.spec_from_file_location("ld", HERE / "run_ladder.py")
src = open(HERE / "run_ladder.py").read().replace("\nmain()\n", "\n")        # reuse eval_f without running main
ns = {"__file__": str(HERE / "run_ladder.py")}; exec(compile(src, "run_ladder.py", "exec"), ns)
pe, eval_f = ns["pe"], ns["eval_f"]

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", type=Path, required=True); ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--step1-csv", type=Path, required=True); ap.add_argument("--traj", type=Path, required=True)
    a = ap.parse_args()
    if a.output.exists(): sys.exit("output exists")
    a.output.mkdir(parents=True)
    H = sparse.load_npz(a.root / "results/gari-same-stim-adapter/graph_cache/canonical_H.npz").tocsr(); C, V = H.shape; E = H.nnz
    s1 = pd.read_csv(a.step1_csv); s1 = s1[s1.graph == "canonical"]
    dc = np.diff(H.indptr); dv = np.diff(H.tocsc().indptr)
    tr = pd.read_csv(a.traj); t = tr.set_index(["sample_seed", "shot", "engine"]); keys = sorted({(r.sample_seed, r.shot) for r in tr.itertuples()})
    its = {e: np.array([[t.loc[k + (e,)].iterations, t.loc[k + (e,)].relay_legs, t.loc[k + (e,)].syndrome_converged] for k in keys], float) for e in range(4)}
    parts = {k: pe.partition(H, k, "metis", seed=2) for k in (1, 2, 4, 8, 16, 32)}
    rows = []
    for P in (2, 4, 8):
        r = s1[(s1.P == P) & (s1.layout == "ba2")].iloc[0]
        qc = pe.ceil_div(dc, P).sum(); qv = pe.ceil_div(dv, P).sum(); qe = pe.ceil_div(E, P)
        ideal = dict(check=9 * C + 5 * qc + 1, variable=14 * V + 8 * qv + 1, convergence=8 * C + 6 * qc + 1, relay_init=8 * qe + 1)
        act = dict(check=r.check_cycles, variable=r.variable_cycles, convergence=r.convergence_cycles, relay_init=r.relay_init_cycles)
        cal = {k: act[k] / ideal[k] for k in ideal}
        for K, part in parts.items():
            for wn, W in (("W=P", float(P)), ("W=1", 1.0)):
                it, ini = eval_f(H, part, K, P, W, cal, 14)
                for N in (1, 2, 4):
                    cyc_e = np.stack([its[e][:, 0] * it + its[e][:, 1] * ini for e in range(N)])
                    conv = np.stack([its[e][:, 2] for e in range(N)]) == 1
                    masked = np.where(conv, cyc_e, np.inf); best = masked.min(0)
                    cyc = np.where(np.isinf(best), cyc_e.max(0), best)
                    rows.append(dict(N=N, K=K, P=P, link=wn, total_lanes=N * K * P, cycles_per_iter=it, mean_cycles=cyc.mean(),
                                     p95_cycles=np.percentile(cyc, 95), p99_cycles=np.percentile(cyc, 99)))
    d = pd.DataFrame(rows)
    for w in ("W=P", "W=1"):
        x = d[d.link == w].copy()
        for perf in ("mean_cycles", "p95_cycles"):
            nd = []
            for i, rr in x.iterrows():
                dom = ((x.total_lanes <= rr.total_lanes) & (x[perf] <= rr[perf]) & ((x.total_lanes < rr.total_lanes) | (x[perf] < rr[perf]))).any()
                nd.append(not dom)
            d.loc[x.index, f"pareto_{perf}"] = nd
    d.to_csv(a.output / "nkp_grid.csv", index=False)
    pd.set_option("display.width", 200)
    for w in ("W=P", "W=1"):
        print(w); print(d[(d.link == w) & d.pareto_mean_cycles].sort_values("total_lanes")[["N", "K", "P", "total_lanes", "mean_cycles", "p95_cycles"]].round(0).to_string(index=False))
main()
