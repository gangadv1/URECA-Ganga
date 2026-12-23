# Step 2: GARI-style serial-layered baseline in the folding cost model

Evidence class: **MODELED cycles** from an analytic cost rule chosen in `run_gari_style_baseline.py`.
Not RTL, not FPGA timing, not a GARI measurement. Graphs are the p=0.003 Gross-code D_X / D_Z / D_XZ
blocks from `results/gari-same-stim-adapter/graph_cache/expanded_H.npz` (via step 1 loaders).

## Rule
Checks are processed in order. Each check's variables are read in chunks of P; chunk cost = largest
number of variables in one bank (bank conflicts retry). Write-back overlaps the next read and
check-to-variable messages never conflict. First iteration adds 10 pipeline-fill cycles (paper figure).
Omitted: U/V unit, crossbar overhead, hazards, D_X/D_Z alternation effects.

## Sanity gate (passed)
Conflict-free first-fit colouring with enough lanes gives exactly 1 cycle per check: D_XZ = 1,728
(the GARI paper's cycles per iteration). 42 colours needed; lower bound 35 (max check degree).

## Results (modeled, cycles per iteration, D_XZ)
| P | original | greedy bank map | ideal sum ceil(deg/P) | flooding BA2 (step 1) / layered greedy |
|---|---|---|---|---|
| 2 | 39,313 (+32.5%) | 34,438 (+16.1%) | 29,664 | 33.4x |
| 4 | 26,531 (+78.0%) | 21,146 (+41.9%) | 14,904 | 36.3x |
| 8 | 16,700 (+103.5%) | 12,762 (+55.5%) | 8,208 | 46.3x |
The flooding/layered ratio is the schedule + controller structure gap on the same graph and bank rule.
It is not a Relay-BP vs GARI result: algorithms, iteration counts and LER differ.

## Memory assignment (`memory_assignment.csv`)
- first-fit: 42 memories, max load 252 (D_X) / 267 (D_Z); paper reports 45 tiles, max 345 / 286
  (different circuit, p=0.002; not directly comparable).
- `least_loaded_greedy` FAILED at 35/40/45 memories: a heuristic weakness, not proof of infeasibility.
- `first_fit_then_local_balance` (added) succeeds, verified conflict-free (1 cycle/check): at 42 memories
  max load 199 / 218; at 45 memories 183 / 200.
