# Step 21: N x P grid (optimal N and P), BA2 layout

Evidence: iterations / convergence / logical correctness = MEASURED-SOFTWARE (128 frozen shots, p=0.003, 4 engines per shot, from
`results/canonical-n1-n2-n4-joint-sweep`). Cycles = MODELED (iterations x per-iteration cost(P) + relay legs x relay-init cost(P);
BA2 layout rebuilt for each P with the validated `folding-factor-sweep` code). Lanes N*P and 878 BRAM36/engine = ANALYTICAL.
No FPGA numbers. P>4 is modeled only: the RTL fabric is hard-wired to P=4.

Run: `python3 run_np_grid.py` (numpy, scipy, pandas). 76 s. Files: `np_grid.csv`, `pareto_fronts.csv`, `per_iteration_costs_by_P.csv`.

Method change vs step 4: N<4 is averaged over ALL engine subsets (engines are exchangeable), not the first N engines.
N=4 reproduces step 4 exactly (P=2 490.4M, P=4 319.0M, P=8 222.3M). N=1 and N=2 differ because engine 0 happened to be slower
than average: step 4's "N=2 saves 35%" becomes 29.8% here.

Mean modeled cycles (millions), BA2:
| N \ P | 1 | 2 | 4 | 8 | 16 |
|---|---|---|---|---|---|
| 1 | 1547 | 908 | 591 | 412 | 344 |
| 2 | 1086 | 637 | 415 | 289 | 242 |
| 3 | 913 | 536 | 349 | 243 | 203 |
| 4 | 836 | 490 | 319 | 222 | 186 |

Findings
- N and P multiply: going N=1->2 saves 29.8% at every P; 2->3 15.9%; 3->4 8.5%. P=1->2 saves 41%, 2->4 35%, 4->8 30%, 8->16 16%.
- P has diminishing returns because lane utilization falls: 1.00 (P=1), 0.86 (2), 0.67 (4), 0.49 (8), 0.31 (16).
- At equal lanes N is a worse way to cut MEAN latency (N1P8 412M vs N2P4 415M vs N4P2 490M) but a much better way to cut TAIL and failures:
  p99 4317M / 3542M / 2217M, convergence 98.8% / 99.9% / 100%.
- N costs memory (878 BRAM36 per engine, ideal); P does not in this model, so the BRAM-only Pareto front is trivially P=16.
- Caveats: 128 shots (p99 rests on about 2 shots); convergence 98.8% at N=1 is 126/128-ish; no latency in time (clock unknown); no LUT cost per lane.
