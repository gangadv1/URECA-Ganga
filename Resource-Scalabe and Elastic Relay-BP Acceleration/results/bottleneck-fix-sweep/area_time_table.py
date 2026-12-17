#!/usr/bin/env python3
"""Joins (a) modeled layered cycles per decode (bottleneck_fix_sweep.csv, middle scenario) with (b) area:
 - check-tile logic LUT/DSP: Yosys counts of the layered check-update tile, generic Xilinx 7-series mapping
   (results/layered-engine-cycle-model/rtl/README.md; W=256 extrapolated linearly there).
 - BRAM: ANALYTICAL estimate from memory bits (assumptions below). Not synthesized.
Excluded from area: crossbar between banks, check-order ROM, relay blend unit, controller, pipeline registers."""
import math, csv
from pathlib import Path
C, V, E = 1728, 67752, 391320
BELIEF, MSG, IDX, PRIOR, GAMMA = 22, 18, 17, 18, 5          # bit widths (belief/message widths from the tile sketch; others from the flooding RTL)
def banked(items, bits, W):                                  # W separate banks, BRAM18 granularity -> BRAM36-equivalents
    per_bank = math.ceil(items / W) * bits
    return W * max(1, math.ceil(per_bank / 18432)) / 2
def wide(items, bits, W):                                    # wide words read W entries per cycle: capacity or port-width floor
    return max(math.ceil(items * bits / 36864), math.ceil(W * bits / 72))
TILE = {16: (4286, 16), 32: (8532, 32), 64: (16990, 64), 128: (33813, 128), 256: (67600, 256)}   # (LUT, DSP); 256 extrapolated
rows = {int(r["W_lanes_and_banks"]): r for r in csv.DictReader(open(Path(__file__).parent / "bottleneck_fix_sweep.csv"))
        if r["scenario"] == "middle" and r["N"] == "1"}
out = []
for W in (16, 32, 64, 128, 256):
    bram = banked(V, BELIEF, W) + wide(E, MSG, W) + wide(E, IDX, W) + banked(V, PRIOR, W) + banked(V, GAMMA, W)
    lut, dsp = TILE[W]; r = rows[W]
    out.append(dict(W=W, check_tile_LUT=lut, check_tile_DSP=dsp, BRAM36_equiv_analytical=round(bram),
                    mean_cycles_N1=int(r["mean_cycles_per_decode"]), times_GARI_ref=r["times_GARI_reference"]))
out.append(dict(W="flooding engine today (Yosys, N=1)", check_tile_LUT=14111, check_tile_DSP=1, BRAM36_equiv_analytical=1010,
                mean_cycles_N1=264_000_000, times_GARI_ref="~1100"))
with open(Path(__file__).parent / "area_time_table.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
for o in out: print(o)
