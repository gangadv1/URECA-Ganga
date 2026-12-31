# Standardized comparison: Relay-BP designs vs GARI (iterations, cycles per iteration, cycles per decode, error rate)

No seconds, no Fmax, no assumed clock (basis: iterations, cycles per iteration and error rate only). Evidence: measured-software (iterations, accuracy), modeled (cycles), analytical (BRAM), paper-reported (GARI cycles per iteration).
Common basis: Gross [[144,12,12]], circuit-level, memory-Z, 12 rounds, p=0.003, frozen STIM circuit and paired sample panel. Relay-BP rows: 128 shots (flooding; layered 128 for cycles, 512 held-out for accuracy). GARI row: 640 shots of the same panel. Shot counts differ; stated per row.
Units: cycles per decode = mean iterations x cycles per iteration. "edges per cycle" = 391,320 canonical edges / cycles per iteration (graph-size-independent throughput). x_GARI = cycles per decode / 13,274.
Not established: same-basis per-shot agreement with GARI (matched audit still NOT_READY); iteration is not the same unit across designs (flooding = full check+variable+convergence passes; layered = one sweep over all checks; GARI = one sweep over its transformed D_X/D_Z graph, 57,744 edges).

## T1. Accuracy and effort, p=0.003
| Design | Shots | Failures (95% Wilson) | Mean iterations | Cycles/iteration | Cycles/decode (mean) | x GARI |
|---|---|---|---|---|---|---|
| GARI NMS, 1 member (native, measured) | 640 | 2 (0.31%; 0.09-1.13%) | 7.64 (median 5, p99 29.6) | 1,738 (paper) | 13,274 | 1 |
| Relay-BP layered, N=1, W=256, middle | 512 held-out | 1 (0.20%; 0.03-1.10%) | 76.5 (128 tuning shots) | 8,121 (modeled) | 621,256 | 46.8 |
| Relay-BP layered, N=2, W=256, middle | 512 held-out | 0 (0.00%; 0.00-0.74%) | 60.8 | 8,121 | 493,757 | 37.2 |
| Relay-BP flooding BA2, N=2, P=4 | 128 | 0.13% engine-averaged | 191 (N=1 canonical) | about 4.28M unpipelined / 1.38M pipelined (modeled) | 415M (unpipelined grid) | about 31,000 |
Notes: accuracy and iterations for layered come from different shot sets (held-out vs tuning); layered is not bit-exact to IBM Relay-BP. The flooding 415M comes from the unpipelined N x P grid; the pipelined estimate (~264M, N=1,P=4) is a separate estimate that was not run. GARI iterations are measured on this panel; its cycles/iteration is the paper's number, not re-measured.

## T2. Trade-off, N x P (flooding, BA2): table1_flooding_NxP.csv
Mean modeled cycles (M): N=1/2/4 at P=4: 591/415/319; at P=16: 344/241/186. N cuts mean 30% (1->2), P cuts it 41% (1->2), 35% (2->4), 30% (4->8), 16% (8->16); lane utilization 0.86/0.67/0.49/0.31 at P=2/4/8/16. At equal lanes N is worse for mean but better for tail and convergence (p99 N1P8 4,317M vs N4P2 2,217M). BRAM per engine 878 (analytical, ideal); P adds none in this model (not checked: LUT per lane). P>4 is modeled only (RTL is P=4).

## T3. Trade-off, N x W (layered): table2_layered_NxW.csv
At W=256: 504k/621k cycles per decode (N=1 optimistic/middle), 401k/494k (N=2). Cycles per iteration fall 7.2x from W=16 to W=256 (58,989 to 8,121). Doubling W gives ~1.7x at small W and ~1.5x near W=256 (hazard and bank-occupancy floor).
Iterations: reordered check order, measured software (N=1 76.5, N=2 60.8, 128 shots, all converged and correct). Natural-order/conservative rows are in layered-engine-cycle-model.

## T4. Folding heuristics vs GARI's structure (same graph family, modeled flooding cycles per iteration, BA2 vs original; from folding-model-on-gari-graphs)
| Graph | P=2 | P=4 | P=8 | BA2 gain |
|---|---|---|---|---|
| canonical Gross (391,320 edges) | 6.73M | 4.28M | 2.84M | -6.7/-10.0/-11.1% |
| GARI expanded (193,248 edges) | 4.44M | 3.40M | 2.85M | -6.4/-7.1/-6.1% |
| GARI D_X+D_Z block (57,744 edges) | 1.15M | 0.77M | 0.59M | -5.2/-8.1/-7.2% |
GARI streaming bound for the D_X+D_Z block: 29,664 / 14,904 / 8,208 cycles at P=2/4/8 and 1,728 at P=35, equal to GARI's 1,738 cycles/iteration. Our folded flooding model is 39x/51x/72x above that bound; the cost is per-variable controller overhead (14 cycles per variable), not bank conflicts (retries <= 8.5% of cycles after BA2). Same graph, different machine and schedule, so this explains the gap rather than benchmarks a speedup.
Folding-heuristic quality (Ravi-Lloyd style, small instances) is in folding-ratio-small-instances and not comparable to GARI (GARI uses no graph folding heuristic).

## T5. LER vs p
Relay-BP flooding (paper-ler-reproduction-expanded, 256-512 shots): p=0.001-0.004 0 failures (upper 95% 0.74%-1.4%), p=0.005 19/256 = 7.4% (4.8-11.3%). GARI NMS 1 member: p=0.003 2/640; p=0.005 391/10,000 = 3.91% (3.55-4.31%), 24-member ensemble approximation 0.80%. Layered Relay-BP: p=0.003 only; other p not run. No overlapping p with enough failures except p=0.005, where flooding Relay-BP (7.4%, 256 shots) is worse than GARI-1 (3.91%): one-member, different iteration budgets and ensembles, so not a ranking.
Published per-round numbers for other decoders are in ../rtl-and-cycle-model-recheck/README.md (not converted: different circuits/noise).

## What this does NOT show
Layered LER at p<0.003; layered vs flooding accuracy on the same shots; same-shot GARI vs Relay-BP agreement; any real time; any area for the layered design except tile LUTs in bottleneck-fix-sweep.
