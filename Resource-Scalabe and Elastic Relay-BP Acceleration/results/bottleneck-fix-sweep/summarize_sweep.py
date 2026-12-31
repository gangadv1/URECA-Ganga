#!/usr/bin/env python3
"""Reads the existing layered cycle-model sweep (results/layered-engine-cycle-model, W=16..256 lanes/banks, Lat=8) and
turns it into a bottleneck-fix table: mean modeled cycles per decode, ratio to the GARI reference, speed-up over the
current flooding design. Nothing is re-simulated here. MODELED cycles; iterations are MEASURED-SOFTWARE (layered variant)."""
import csv, pandas as pd
from pathlib import Path
R = Path(__file__).resolve().parents[1] / "layered-engine-cycle-model/results"
it = pd.read_csv(R / "cycles_per_iteration.csv"); it = it[it.Lat == 8]
# valid pairings (layered-engine-cycle-model README): reordered iterations with optimistic/middle, natural iterations with conservative
ITERS = {("reordered", 1): 76.5, ("reordered", 2): 60.8, ("natural", 1): 69.8, ("natural", 2): 60.5}   # from w256_lat8_summary.csv
GARI = {1: 231_000, 2: 153_000}                     # GARI-style reference on the same shots (analytical), cycles per decode
NOW = 264_000_000                                   # current pipelined flooding design, N=1, P=4 (arithmetic estimate: 617.1M x 0.428, not run)
rows = []
for _, r in it.iterrows():
    scen = r.scenario.split(":")[0]; order = "natural" if scen == "conservative" else "reordered"
    for N in (1, 2):
        cyc = r.cycles_per_iter * ITERS[(order, N)]
        rows.append(dict(W_lanes_and_banks=int(r.W), N=N, scenario=scen, cycles_per_iteration=int(r.cycles_per_iter),
                         mean_iterations=ITERS[(order, N)], mean_cycles_per_decode=round(cyc),
                         times_GARI_reference=round(cyc / GARI[N], 1), speedup_vs_current_N1P4=round(NOW / cyc, 0) if N == 1 else None))
df = pd.DataFrame(rows).sort_values(["N", "scenario", "W_lanes_and_banks"])
df.to_csv(Path(__file__).parent / "bottleneck_fix_sweep.csv", index=False)
print(df.to_string(index=False))
