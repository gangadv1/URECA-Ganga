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

## Where the area goes (one engine, hierarchical, `breakdown_engine_hierarchical.csv`)
| Block | LUT | FF | BRAM36-equiv |
|---|---|---|---|
| Memory fabric: RAM banks | 4,693 | 120 | 894 |
| Memory fabric: control/glue | 7,790 | 300 | 0 |
| Variable controller | 1,837 | 1,221 | 0 |
| Check controller | 1,520 | 470 | 72 |
| Convergence controller | 663 | 357 | 0 |
| Relay-init controller | 448 | 398 | 0 |
| Datapath helpers, engine glue | 1,327 | 441 | 44 |
| **Total** | **18,278** | **3,307** | **1,010** |

The memory fabric is about 68% of the logic and about 89% of the BRAM. The four controllers together are only about 4.5k LUT.
(N=2 breakdown: `breakdown_n2_top_hierarchical.csv`; its "engine glue / other" row also contains the first-success arbiter.)

## Limits (read before quoting)
- Flattened N=2 synthesis did not finish in over an hour. The full N=2 top was then synthesized hierarchically
  (each block once, no flattening): 37,594 LUT, 7,414 FF, 2,020 BRAM36-equiv, 2 DSP. Hierarchical numbers are
  higher than flattened ones (about +30% LUT for one engine: 18,278 vs 14,111) because blocks are not optimized
  across their boundaries, so treat flattened as the best estimate and hierarchical as an upper bound on logic.
  BRAM is identical either way.
- No Fmax, no place-and-route, no power. Yosys counts are estimates; Vivado numbers will differ.
- Cycle columns are modeled and predate the pipelining speed-up; they are not FPGA time.
- Yosys prints "multiple conflicting drivers" warnings. They all have one cause: a shared `integer`
  loop index (`lane`, `i`) used in both a combinational and a clocked block (check, convergence and
  relay-init controllers, and the memory fabric). A loop index is unrolled to constants and costs no hardware.
  Checked on the relay-init controller: giving the clocked block its own index (`loop_variable_check/`)
  leaves the N=2 simulation outputs identical (stall 0/0 and 0/7, 0 failures) and changes the engine LUT
  count from 14,143 to 14,111 (ABC noise, 0.2%); BRAM is unchanged. The repo RTL was not edited.
- BRAM dominates: ~1,010 BRAM36-equiv per engine, and every engine holds its own copy of the graph.
- Only P=4 exists in RTL; P=8 is not synthesized.

## Running real Vivado OOC synthesis (`vivado_ooc/`)
```sh
cd vivado_ooc
./run_all.sh <target-part> 4.0      # synthesis only, 4 ns clock target (250 MHz)
# then, for place and route (realistic Fmax and power):
vivado -mode batch -source synth_ooc.tcl -tclargs relay_bp_single_engine_memory_p4_pipe <target-part> 4.0 1
```
- Needs Vivado installed and the professor's target FPGA part (the default in the script is a placeholder).
- `parse_vivado_util.py` collects LUT/FF/BRAM/DSP into `vivado_resources.csv`. It has not been tested on a
  real Vivado report; check the first output by eye against the `.rpt` files.
- None of the Vivado scripts were run here (no Vivado available).
