#!/usr/bin/env python3
"""Step 4: (A) N x P sweep from the archived 128-shot canonical trajectories, (B) work-normalised
timing comparison with a GARI-style layered baseline, (C) Pareto candidates for N and P.

Evidence classes (kept separate on purpose):
  MEASURED-SOFTWARE : iterations, relay legs, convergence, logical correctness per trajectory
                      (results/canonical-n1-n2-n4-joint-sweep/canonical_trajectories.csv, 128 frozen shots, p=0.003).
  MODELED           : cycles = iterations*(check+variable+convergence cycles) + legs*relay_init cycles, with the
                      per-phase cycle numbers from step 1 (canonical graph, original and BA2 layouts). Same formula
                      as the archived run_canonical_joint_sweep.py (cycle_metrics).
  ANALYTICAL        : lane count N*P, per-engine ideal BRAM36 capacity 878 (relaybp_memory_summary.json; not synthesis).
  PAPER-REPORTED    : GARI 2.28 avg iterations (p=0.001), 1,728 cycles/iteration + 10 fill, ~274 MHz.
  SOFTWARE-REPRODUCED GARI: 3.352 mean iteration index (p=0.002, 917,504 shots; gari-native-reproduction).
No FPGA synthesis, Fmax, LUT/BRAM measurement or power is used anywhere.
"""
import argparse, csv, json, sys
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ENGINE_BRAM36_IDEAL = 878          # analytical, relaybp_memory_summary.json
GARI_FILL, GARI_CHECKS = 10, 1728  # paper
GARI_ITER_PAPER_P0001, GARI_ITER_REPRO_P0002 = 2.28, 3.3519254411969865
RNG = np.random.default_rng(20261101)


def pct(x, q): return float(np.percentile(x, q))


def boot_mean(x, n=4000):
    idx = RNG.integers(0, len(x), (n, len(x)))
    m = np.asarray(x)[idx].mean(axis=1)
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True, help="project directory")
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--step1-csv", type=Path, default=HERE.parent / "folding-model-on-gari-graphs/folding_on_gari_graphs.csv")
    ap.add_argument("--step2-csv", type=Path, default=HERE.parent / "gari-style-serial-baseline-model/gari_style_baseline.csv")
    a = ap.parse_args()
    if a.output.exists(): sys.exit("output exists")
    a.output.mkdir(parents=True)
    traj = pd.read_csv(a.root / "results/canonical-n1-n2-n4-joint-sweep/canonical_trajectories.csv")
    s1 = pd.read_csv(a.step1_csv)
    s2 = pd.read_csv(a.step2_csv)
    shots = sorted({(r.sample_seed, r.shot) for r in traj.itertuples()})

    # ---------- A. N x P sweep ----------
    rows, per = [], []
    for layout in ("original", "ba2"):
        for p in (2, 4, 8):
            ph = s1[(s1.graph == "canonical") & (s1.P == p) & (s1.layout == layout)].iloc[0]
            it_cost = int(ph.check_cycles + ph.variable_cycles + ph.convergence_cycles)
            init_cost = int(ph.relay_init_cycles)
            t = traj.assign(cyc=traj.iterations * it_cost + traj.relay_legs * init_cost).set_index(["sample_seed", "shot", "engine"])
            for n in (1, 2, 4):
                cyc, conv, ok, bad = [], [], [], []
                for key in shots:
                    cand = [t.loc[key + (e,)] for e in range(n)]
                    good = [c for c in cand if c.syndrome_converged == 1]
                    sel = min(good, key=lambda c: c.cyc) if good else max(cand, key=lambda c: c.cyc)
                    cyc.append(float(sel.cyc)); conv.append(int(sel.syndrome_converged))
                    ok.append(int(sel.logical_correct)); bad.append(int(sel.syndrome_valid_logical_error))
                    per.append(dict(layout=layout, P=p, N=n, sample_seed=key[0], shot=key[1], cycles=float(sel.cyc)))
                lo, hi = boot_mean(cyc)
                rows.append(dict(layout=layout, N=n, P=p, lanes=n * p, shots=len(cyc), converged=sum(conv),
                                 logical_correct=sum(ok), syndrome_valid_logical_errors=sum(bad),
                                 mean_cycles=np.mean(cyc), mean_ci95_lo=lo, mean_ci95_hi=hi, median_cycles=pct(cyc, 50),
                                 p95_cycles=pct(cyc, 95), p99_cycles=pct(cyc, 99), max_cycles=max(cyc),
                                 engines_bram36_ideal_analytical=n * ENGINE_BRAM36_IDEAL, lane_cycle_cost=n * p * np.mean(cyc)))
    sw = pd.DataFrame(rows)
    # paired bootstrap of N effect at fixed (layout,P): mean(N=1 - N)
    pr = pd.DataFrame(per)
    eff = []
    for (lay, p), g in pr.groupby(["layout", "P"]):
        base = g[g.N == 1].sort_values(["sample_seed", "shot"]).cycles.to_numpy()
        for n in (2, 4):
            x = g[g.N == n].sort_values(["sample_seed", "shot"]).cycles.to_numpy()
            d = base - x
            lo, hi = boot_mean(d)
            eff.append(dict(layout=lay, P=p, N=n, mean_saving_vs_N1=d.mean(), saving_ci95_lo=lo, saving_ci95_hi=hi,
                            saving_percent=100 * d.mean() / base.mean(), shots_improved=int((d > 0).sum())))
        x2 = g[g.N == 2].sort_values(["sample_seed", "shot"]).cycles.to_numpy()
        x4 = g[g.N == 4].sort_values(["sample_seed", "shot"]).cycles.to_numpy()
        d = x2 - x4
        lo, hi = boot_mean(d)
        eff.append(dict(layout=lay, P=p, N="4_vs_2", mean_saving_vs_N1=d.mean(), saving_ci95_lo=lo, saving_ci95_hi=hi,
                        saving_percent=100 * d.mean() / x2.mean(), shots_improved=int((d > 0).sum())))
    eff = pd.DataFrame(eff)

    # ---------- Pareto (BA2) ----------
    b = sw[sw.layout == "ba2"].copy()
    def front(df, cost, perf):
        keep = []
        for i, r in df.iterrows():
            dom = ((df[cost] <= r[cost]) & (df[perf] <= r[perf]) & ((df[cost] < r[cost]) | (df[perf] < r[perf]))).any()
            keep.append(not dom)
        return df[keep]
    fronts = []
    for cost, perf in (("N", "mean_cycles"), ("lanes", "mean_cycles"), ("N", "p99_cycles"), ("lanes", "p99_cycles")):
        for r in front(b, cost, perf).itertuples():
            fronts.append(dict(resource_axis=cost, latency_axis=perf, N=r.N, P=r.P, value=getattr(r, perf)))
    fronts = pd.DataFrame(fronts)

    mg = []
    lk = {(r.N, r.P): r for r in b.itertuples()}
    for (n, p), r in lk.items():
        for (n0, p0) in ((n // 2, p), (n, p // 2)):
            if (n0, p0) in lk and (n0, p0) != (n, p):
                q = lk[(n0, p0)]
                mg.append(dict(step=f"N{n0}P{p0}->N{n}P{p}", added_lanes=r.lanes - q.lanes, added_engines=n - n0,
                               mean_cycle_saving=q.mean_cycles - r.mean_cycles,
                               saving_percent=100 * (q.mean_cycles - r.mean_cycles) / q.mean_cycles,
                               saving_per_added_lane=(q.mean_cycles - r.mean_cycles) / (r.lanes - q.lanes)))
    mg = pd.DataFrame(mg).sort_values("step")
    mg.to_csv(a.output / "marginal_gains_ba2.csv", index=False)
    print(mg.round(1).to_string(index=False))

    # ---------- B. work-normalised comparison ----------
    ed_relay = int(s1[(s1.graph == "canonical")].iloc[0].edges)
    ed_gari = int(s1[(s1.graph == "dxz")].iloc[0].edges)          # D_X/D_Z block only (serial unit)
    from scipy import sparse
    ed_gari_full = int(sparse.load_npz(a.root / "results/gari-same-stim-adapter/graph_cache/expanded_H.npz").nnz)  # whole expanded graph incl. U,V and identity rows
    wn = []
    for p in (2, 4, 8):
        ph = s1[(s1.graph == "canonical") & (s1.P == p) & (s1.layout == "ba2")].iloc[0]
        ic = int(ph.check_cycles + ph.variable_cycles + ph.convergence_cycles)
        wn.append(dict(design="Relay-BP flooding BA2 (modeled)", P=p, edges_per_iteration=ed_relay, cycles_per_iteration=ic,
                       edges_per_cycle=ed_relay / ic))
        g = s2[(s2.graph == "dxz") & (s2.P == p) & (s2.layout == "greedy")].iloc[0]
        wn.append(dict(design="GARI-style layered D_XZ greedy (modeled)", P=p, edges_per_iteration=ed_gari,
                       cycles_per_iteration=int(g.cycles_per_iteration), edges_per_cycle=ed_gari / int(g.cycles_per_iteration)))
    wn.append(dict(design="GARI paper: whole expanded graph / 1,728+10 cycles (U/V unit overlaps D_X/D_Z per paper)", P="~35 (tiles 45)", edges_per_iteration=ed_gari_full,
                   cycles_per_iteration=GARI_CHECKS + GARI_FILL, edges_per_cycle=ed_gari_full / (GARI_CHECKS + GARI_FILL)))
    wn = pd.DataFrame(wn)

    # ---------- C. decode-level cycles (inputs of different evidence classes, p NOT matched) ----------
    it = traj[traj.engine == 0].iterations
    r4 = s1[(s1.graph == "canonical") & (s1.P == 4) & (s1.layout == "ba2")].iloc[0]
    dec = [
        dict(item="Relay-BP N=1 P=4 BA2 mean iterations", value=float(it.mean()), evidence="measured-software, p=0.003, 128 shots, includes all relay legs"),
        dict(item="Relay-BP N=1 P=4 BA2 median iterations", value=float(it.median()), evidence="measured-software, p=0.003"),
        dict(item="Relay-BP N=1 P=4 BA2 mean modeled cycles", value=float(sw[(sw.layout=='ba2')&(sw.N==1)&(sw.P==4)].mean_cycles.iloc[0]), evidence="modeled"),
        dict(item="GARI paper avg iterations single decoder", value=GARI_ITER_PAPER_P0001, evidence="paper-reported, p=0.001"),
        dict(item="GARI reproduced mean iteration index", value=GARI_ITER_REPRO_P0002, evidence="software reproduction, p=0.002, 917,504 shots"),
        dict(item="GARI-style cycles/decode at paper iterations", value=GARI_FILL + GARI_CHECKS * GARI_ITER_PAPER_P0001, evidence="analytical from paper figures (D_X/D_Z unit only)"),
        dict(item="GARI-style cycles/decode at reproduced iterations", value=GARI_FILL + GARI_CHECKS * GARI_ITER_REPRO_P0002, evidence="analytical, mixes p=0.002 iterations with paper cycle rule"),
    ]
    dec = pd.DataFrame(dec)
    # decomposition: ratio of Relay-BP N=1,P=4,BA2 decode cycles to GARI-style, split into factors
    cyc_ratio = float(dec.value[2]) / float(dec.value[6])
    iter_factor = float(dec.value[0]) / GARI_ITER_REPRO_P0002
    per_iter_factor = int(r4.check_cycles + r4.variable_cycles + r4.convergence_cycles) / GARI_CHECKS
    decomp = dict(total_cycle_ratio=cyc_ratio, iteration_count_factor=iter_factor, cycles_per_iteration_factor=per_iter_factor,
                  edges_per_iteration_factor=ed_relay / ed_gari_full,
                  cycles_per_iteration_after_removing_graph_size=per_iter_factor / (ed_relay / ed_gari_full),
                  note_graph_size="edges compared: Relay-BP 391,320 vs GARI whole expanded graph 193,248 (not the 57,744 D_X/D_Z block)",
                  warning="iteration counts come from different p (0.003 vs 0.002/0.001) and different shot counts; this is a decomposition, not a verdict")

    sw.to_csv(a.output / "np_sweep.csv", index=False)
    eff.to_csv(a.output / "n_effect_paired_bootstrap.csv", index=False)
    fronts.to_csv(a.output / "pareto_candidates_ba2.csv", index=False)
    wn.to_csv(a.output / "work_normalised_throughput.csv", index=False)
    dec.to_csv(a.output / "decode_level_inputs.csv", index=False)
    (a.output / "decomposition.json").write_text(json.dumps(decomp, indent=2) + "\n")
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
    print(sw[sw.layout == "ba2"][["N", "P", "lanes", "converged", "logical_correct", "mean_cycles", "mean_ci95_lo", "mean_ci95_hi", "median_cycles", "p95_cycles", "p99_cycles", "lane_cycle_cost"]].round(0).to_string(index=False))
    print(eff[eff.layout == "ba2"].round(1).to_string(index=False))
    print(fronts.to_string(index=False)); print(wn.round(3).to_string(index=False)); print(dec.to_string(index=False)); print(json.dumps(decomp, indent=1))


main()
