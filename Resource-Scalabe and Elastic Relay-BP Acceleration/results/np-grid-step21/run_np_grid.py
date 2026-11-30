#!/usr/bin/env python3
"""Step 21: N x P grid. Evidence: iterations/convergence/logical = MEASURED-SOFTWARE (128 frozen shots, p=0.003, 4 engines);
cycles = MODELED (iterations*iter_cost(P) + legs*relay_init_cost(P), BA2 layout rebuilt per P); lanes N*P and 878 BRAM36/engine = ANALYTICAL.
N<4 is averaged over ALL engine subsets (engines are exchangeable), not just the first N. No FPGA numbers."""
import csv, importlib.util, itertools, json, sys, time
from pathlib import Path
import numpy as np, pandas as pd

OUT = Path(__file__).resolve().parent; ROOT = OUT.parents[1]
def _mod(n, p):
    sp = importlib.util.spec_from_file_location(n, p); m = importlib.util.module_from_spec(sp); sys.modules[n] = m; sp.loader.exec_module(m); return m
sw = _mod("psweep", ROOT/"results/folding-factor-sweep/run_p_sweep.py"); bm = sw.ba; fm = sw.fm
PS = [1, 2, 3, 4, 6, 8, 12, 16]; NS = [1, 2, 3, 4]; BRAM_ENGINE = 878

def costs(g, P):
    out = {}
    sw.configure(P)
    original = fm.layouts(g["H"], g["co"], g["cn"], g["fo"], g["fn"])[0]
    lay, _, _, _, _ = sw.frozen_layout(g, P)
    for name, L in (("original", original), ("BA2", lay)):
        ph, tot = fm.profile(L, g["check_part"], g["fault_part"])
        out[name] = dict(iter_cost=sum(ph[k]["estimated_cycles"] for k in ("check", "variable", "convergence")),
                         relay_init_cost=ph["relay_init"]["estimated_cycles"], retries=tot["retry_subsets"],
                         lane_util=tot["mean_lane_utilization"])
    return out

def main():
    t0 = time.perf_counter(); sw.configure(4); g = bm.load()
    crow = []; C = {}
    for P in PS:
        try:
            C[P] = costs(g, P)
        except Exception as e:                      # record, never hide
            print("P", P, "FAILED", repr(e), flush=True); crow.append(dict(P=P, layout="ERROR", note=repr(e))); continue
        for lay, v in C[P].items(): crow.append(dict(P=P, layout=lay, **v))
        print("P", P, C[P]["BA2"], flush=True)
    pd.DataFrame(crow).to_csv(OUT/"per_iteration_costs_by_P.csv", index=False)

    traj = pd.read_csv(ROOT/"results/canonical-n1-n2-n4-joint-sweep/canonical_trajectories.csv")
    keys = sorted({(r.sample_seed, r.shot) for r in traj.itertuples()})
    T = {k: grp.sort_values("engine") for k, grp in traj.groupby(["sample_seed", "shot"])}
    rows = []
    for lay in ("original", "BA2"):
        for P, c in C.items():
            ic, rc = c[lay]["iter_cost"], c[lay]["relay_init_cost"]
            for N in NS:
                cyc, conv, ok, bad = [], [], [], []
                for k in keys:
                    t = T[k]; it = t.iterations.to_numpy(); lg = t.relay_legs.to_numpy(); cy = it*ic + lg*rc
                    cv = t.syndrome_converged.to_numpy(); lc = t.logical_correct.to_numpy(); sv = t.syndrome_valid_logical_error.to_numpy()
                    for sub in itertools.combinations(range(4), N):
                        s = list(sub); good = [i for i in s if cv[i] == 1]
                        i = min(good, key=lambda j: cy[j]) if good else max(s, key=lambda j: cy[j])
                        cyc.append(cy[i]); conv.append(cv[i]); ok.append(lc[i]); bad.append(sv[i])
                cyc = np.asarray(cyc); w = len(cyc)/len(keys)   # subsets per shot (for counts per shot)
                rows.append(dict(layout=lay, N=N, P=P, lanes=N*P, bram36_ideal_analytical=N*BRAM_ENGINE,
                    shots=len(keys), converged_rate=float(np.mean(conv)), logical_correct_rate=float(np.mean(ok)),
                    syndrome_valid_logical_error_rate=float(np.mean(bad)),
                    mean_cycles=float(cyc.mean()), p50_cycles=float(np.percentile(cyc, 50)), p95_cycles=float(np.percentile(cyc, 95)),
                    p99_cycles=float(np.percentile(cyc, 99)), max_cycles=float(cyc.max()),
                    lane_util=c[lay]["lane_util"], retries_per_pass=c[lay]["retries"]))
    df = pd.DataFrame(rows); df.to_csv(OUT/"np_grid.csv", index=False)
    b = df[df.layout == "BA2"].copy()
    def front(d, cost, perf):
        keep = []
        for _, r in d.iterrows():
            keep.append(not ((d[cost] <= r[cost]) & (d[perf] <= r[perf]) & ((d[cost] < r[cost]) | (d[perf] < r[perf]))).any())
        return d[keep]
    fr = []
    for cost in ("lanes", "bram36_ideal_analytical"):
        for perf in ("mean_cycles", "p99_cycles"):
            for r in front(b, cost, perf).itertuples(): fr.append(dict(cost=cost, perf=perf, N=r.N, P=r.P, lanes=r.lanes, value=getattr(r, perf)))
    pd.DataFrame(fr).to_csv(OUT/"pareto_fronts.csv", index=False)
    (OUT/"manifest.json").write_text(json.dumps(dict(PS=PS, NS=NS, shots=len(keys), runtime_s=time.perf_counter()-t0,
        failed_P=[r["P"] for r in crow if r["layout"] == "ERROR"]), indent=2))
if __name__ == "__main__": main()
