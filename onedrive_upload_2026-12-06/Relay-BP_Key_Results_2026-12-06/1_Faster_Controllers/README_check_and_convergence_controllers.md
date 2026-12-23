# Step 25 - pipelined check and convergence controllers (bit-exact)

New files only; the original controllers are untouched.

Evidence class: RTL simulation (Verilator, toy graphs) + Python cycle model for the Gross graph. Not synthesized; no Fmax/LUT/BRAM numbers.

## RTL simulation results
| Test | Original | Pipelined |
|---|---|---|
| check controller golden TB (cycles) | 243 | 118 |
| check differential, 400 random cases, stall 0 | 172,415 | 73,846 |
| convergence golden TB | 292 | 121 |
| convergence differential, stall 0 | 226,975 | 86,902 |
| single engine + real fabric, stall 0 | 5,862 | 2,877 |
| single engine + real fabric, stall 7 | 6,280 | 3,238 |
| N=2 top (pipelined engines), stall 0/0 | 5,862 | 2,877 |

Engine and N=2 runs: identical convergence flags, winner, first-success cycle ordering, iterations/legs/weights/memories; failed=0 for stall pairs 0/0, 0/7, 7/0.

Note: N=2 cancellation cleanup latency changes with pipelined engines under stall 7 (shot 1: 236 cycles vs 116 original; shot 2: 25 vs 169), depending on where the cancelled engine is in its pipeline. Outcomes are unchanged; this is timing only.

## Gross [[144,12,12]] model (BA2 layout)
check 508,753 -> 204,195; convergence 747,049 -> 251,179; variable 1,958,833 -> 920,881 (step 24);
whole iteration 3,214,635 -> 1,376,255 cycles (-57.2%, 2.34x). Model calibrated cycle-exactly to RTL on toy graphs.

## Costs / limits
- check controller local nu buffer: MAX_CHUNKS=61 for max check degree 242 (~4.4 kbit).
- relay-init phase untouched (BA2 is worse than modulo there).
- Still far slower than GARI; this is not a claim of beating it.
