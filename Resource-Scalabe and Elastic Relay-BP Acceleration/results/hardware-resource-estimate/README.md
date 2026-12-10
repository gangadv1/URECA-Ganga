# Hardware resource estimate (Yosys synthesis)

Gives area in FPGA terms (LUT, FF, BRAM, DSP) for the pipelined P=4 Relay-BP engine, so the
engines-vs-time trade-off can be stated in hardware resources instead of lanes.

## What was run
- Tool: Yosys 0.71 (yowasp-yosys) with the slang SystemVerilog frontend, `synth_xilinx -family xcup`
  (UltraScale+ primitives), flattened, ABC9.
- Design: `relay_bp_single_engine_memory_p4_pipe` (pipelined check, variable, convergence
  controllers + relay-init + 4-bank memory fabric) at Gross size: C=1728, V=67752, E=391320, L=2.
- Gamma RNG and the N=2 first-success arbiter synthesized separately (small).
- Scripts in `scripts/`, tool reports in `stat/`.

## Results (post-synthesis, before place and route)
| Block | LUT | FF | RAMB36 | RAMB18 | BRAM36-equiv | DSP |
|---|---|---|---|---|---|---|
| One engine (Gross size) | 14,143 | 2,455 | 880 | 260 | 1,010 | 1 |
| Gamma RNG | 308 | 218 | 0 | 0 | 0 | 0 |
| N=2 arbiter | 74 | 135 | 0 | 0 | 0 | 0 |

`resource_vs_time.csv` joins these with modeled cycles from the canonical N-scaling run.
N=1 = engine + RNG; N=2 = 2 x (engine + RNG) + arbiter (sum of separately synthesized parts).
N=4, 8, 16 are linear extrapolations (not synthesized; no arbiter for N>2 exists).

## Limits (read before quoting)
- Not synthesized as one N=2 top: that run did not finish in over an hour, so N=2 is a sum of parts.
- No Fmax, no place-and-route, no power. Yosys counts are estimates; Vivado numbers will differ.
- Cycle columns are modeled and predate the pipelining speed-up; they are not FPGA time.
- Yosys warned of conflicting drivers on a signal in the relay-init controller (`lane`); the LUT count
  may shift slightly once that is cleaned up. Not investigated.
- BRAM dominates: ~1,010 BRAM36-equiv per engine, and every engine holds its own copy of the graph.
- Only P=4 exists in RTL; P=8 is not synthesized.
