#!/usr/bin/env python3
"""Step 7b: ladder of result-preserving, MODELED improvements for one engine and the decode-level effect for N=1,2,4.
Rungs: (0) P=4 original layout, K=1; (1) + BA2; (2) + pipelined scalar reads (14->10 cycles/fault, simulated RTL patch, not synthesized);
(3) + K spatial parts (METIS, W=P); (4) hypothetical per-fault cost 5 (NOT a design). Decode-level cycles use the archived
per-trajectory iterations/legs (MEASURED-SOFTWARE) with the per-iteration and per-leg-init cycles of each rung.
Everything keeps decoder math/order unchanged, so decoding results are unchanged by construction; only the schedule is modeled."""
import argparse, importlib.util, sys
from pathlib import Path
import numpy as np, pandas as pd
from scipy import sparse
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("pe", HERE / "run_partitioned_engine.py"); pe = importlib.util.module_from_spec(spec); spec.loader.exec_module(pe)

def eval_f(H, part, k, P, W, calib, f):
    C, V = H.shape; Hc = H.tocoo(); pc, pv = part[:C], part[C:]; ec, ef = pc[Hc.row], pv[Hc.col]; cut = ec != ef
    dc = np.diff(H.indptr); dv = np.diff(H.tocsc().indptr)
    c_k = np.bincount(pc, minlength=k); v_k = np.bincount(pv, minlength=k)
    qc_k = np.bincount(pc, weights=pe.ceil_div(dc, P), minlength=k); qv_k = np.bincount(pv, weights=pe.ceil_div(dv, P), minlength=k)
    e_k = np.bincount(ec, minlength=k)
    chk = (9 * c_k + 5 * qc_k + 1).max() * calib["check"]; var = (f * v_k + 8 * qv_k + 1).max() * calib["variable"]
    cnv = (8 * c_k + 6 * qc_k + 1).max() * calib["convergence"]; ini = (8 * pe.ceil_div(e_k, P) + 1).max() * calib["relay_init"]
    comm1 = max(np.bincount(ec[cut], minlength=k).max(), np.bincount(ef[cut], minlength=k).max()) / W if cut.any() else 0.0
    return chk + var + cnv + 3 * comm1, ini

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", type=Path, required=True); ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--step1-csv", type=Path, required=True); ap.add_argument("--traj", type=Path, required=True)
    a = ap.parse_args()
    if a.output.exists(): sys.exit("output exists")
    a.output.mkdir(parents=True)
    H = sparse.load_npz(a.root / "results/gari-same-stim-adapter/graph_cache/canonical_H.npz").tocsr(); C, V = H.shape; E = H.nnz
    s1 = pd.read_csv(a.step1_csv); s1 = s1[(s1.graph == "canonical") & (s1.P == 4)]
    dc = np.diff(H.indptr); dv = np.diff(H.tocsc().indptr); P = 4
    qc = pe.ceil_div(dc, P).sum(); qv = pe.ceil_div(dv, P).sum(); qe = pe.ceil_div(E, P)
    ideal = dict(check=9 * C + 5 * qc + 1, variable=14 * V + 8 * qv + 1, convergence=8 * C + 6 * qc + 1, relay_init=8 * qe + 1)
    def calib(layout):
        r = s1[s1.layout == layout].iloc[0]
        act = dict(check=r.check_cycles, variable=r.variable_cycles, convergence=r.convergence_cycles, relay_init=r.relay_init_cycles)
        return {k: act[k] / ideal[k] for k in ideal}
    parts = {k: pe.partition(H, k, "metis", seed=2) for k in (1, 8, 16, 32)}
    rungs = [("0 original layout, K=1, 14 cyc/fault", "original", 1, 14), ("1 + BA2 layout", "ba2", 1, 14),
             ("2 + pipelined scalar reads (14->10)", "ba2", 1, 10), ("3 + K=8 METIS parts", "ba2", 8, 10),
             ("3b + K=16 METIS parts", "ba2", 16, 10), ("3c + K=32 METIS parts", "ba2", 32, 10),
             ("4 (hypothetical) 5 cyc/fault, K=32", "ba2", 32, 5)]
    tr = pd.read_csv(a.traj); tr = tr[tr.sample_seed.isin(tr.sample_seed.unique())]
    keys = sorted({(r.sample_seed, r.shot) for r in tr.itertuples()}); t = tr.set_index(["sample_seed", "shot", "engine"])
    out = []
    for name, layout, k, f in rungs:
        it, ini = eval_f(H, parts[k], k, P, float(P), calib(layout), f)
        row = dict(rung=name, K=k, cycles_per_iteration=it, relay_init_per_leg=ini, vs_GARI_1738=it / 1738, lanes_per_engine=k * P)
        for n in (1, 2, 4):
            cyc = []
            for key in keys:
                cand = [t.loc[key + (e,)] for e in range(n)]
                tot = [(float(c.iterations) * it + float(c.relay_legs) * ini, c.syndrome_converged) for c in cand]
                good = [x[0] for x in tot if x[1] == 1]
                cyc.append(min(good) if good else max(x[0] for x in tot))
            row[f"N{n}_mean_cycles"] = float(np.mean(cyc)); row[f"N{n}_p95_cycles"] = float(np.percentile(cyc, 95)); row[f"N{n}_lanes_total"] = n * k * P
        out.append(row); print(name, f"{it:,.0f}", f"{it/1738:,.0f}x GARI/iter", f"N2 mean {row['N2_mean_cycles']:,.0f}", flush=True)
    pd.DataFrame(out).to_csv(a.output / "ladder.csv", index=False)
main()
