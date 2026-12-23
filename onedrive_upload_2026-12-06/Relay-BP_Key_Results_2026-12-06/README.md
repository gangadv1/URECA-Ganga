# Relay-BP FPGA decoder: key results (6 Dec 2026)

Gross [[144,12,12]] code, circuit-level noise p = 0.003. This folder holds only the important results added since the 26 Oct archive. Older work is in `Results_Archive_2026-10-26`.

Evidence classes are kept separate: **simulated** = RTL run in Verilator on small test graphs; **modeled** = cycle model on the full Gross graph; **analytical** = from the GARI paper. Nothing here is synthesized, so there are no Fmax, LUT, BRAM or power numbers.

## 1. Faster controllers (`1_Faster_Controllers`)
The check, variable and convergence controllers used to wait for each memory reply before the next request. The new versions send requests back to back. The arithmetic is unchanged and the outputs match the originals in simulation.

| Phase (modeled, cycles per iteration) | Before | After | Speedup |
|---|---|---|---|
| Check | 508,753 | 204,195 | 2.49x |
| Convergence | 747,049 | 251,179 | 2.97x |
| Variable | 1,958,833 | 920,881 | 2.13x |
| Whole iteration | 3,214,635 | 1,376,255 | 2.34x |

Simulated (full engine, real memory fabric): 5,862 to 2,877 cycles (no stalls), 6,280 to 3,238 (stall 7). RTL is in `rtl/`.
The design is now within about 3% of the single-memory-channel minimum (1,336,072 cycles per iteration).

## 2. Engines vs lanes timing (`2_Engines_vs_Lanes_Timing`)
How modeled decode time changes with the number of engines (N) and lanes (P). N=2, P=4 is the knee of the trade-off.

## 3. GARI comparison (`3_GARI_Comparison`)
- `architecture_comparison`: GARI changes the graph and builds specialized hardware; this work keeps Relay-BP and optimizes folding and memory layout. The two are complementary, and no speed or resource winner is claimed.
- `serial_baseline_model`, `folding_on_gari_graphs`: modeled GARI-style cycle costs.
- `matched_audit`: why a like-for-like GARI vs Relay-BP benchmark is not yet possible.
- `gari_native_reproduction`: the official GARI run reproduced (917,504 shots).

Per decode (modeled): Relay-BP flooding about 617M cycles before and about 264M after pipelining (estimate), against about 231k for the GARI reference on the same shots. The design is still orders of magnitude slower than GARI.

## 4. Layered engine (`4_Layered_Engine`)
A GARI-style layered Relay-BP schedule. Modeled at 256 lanes: 505k to 1.63M cycles per decode against 231k for GARI, so about 2 to 7 times slower. Software iterations were re-measured on held-out shots (`heldout_check`). This is the most promising direction for reaching GARI-class speed.

## 5. Sparsity experiment, negative result (`5_Sparsity_Experiment_Negative_Result`)
Skipping inactive parts of the graph gave no useful saving, because the active set spreads across the whole graph. Included so the result is on record.

## Not covered
Synthesis and timing, tail latency (p99) and logical error rate against other decoders on held-out shots, memory comparison with other decoders, and codes other than Gross.
