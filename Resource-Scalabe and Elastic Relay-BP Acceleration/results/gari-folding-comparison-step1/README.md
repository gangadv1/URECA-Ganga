# Step 1: archived folding model on GARI's graphs

**Evidence class: MODELED structural cycles** (software extrapolation of your archived service model; excludes
controller/RNG/cancellation overhead). Nothing here is RTL, FPGA timing, or a GARI measurement. Written by Claude
(Sonnet 5.5) in a cloud sandbox; rerun it on your machine before citing anything.

## What was run
`run_folding_on_gari_graphs.py` reuses, unchanged, `results/graph-partitioning-folding-model/run_folding_layout_comparison.py`
and the archived BA2 builders in `results/bank-aware-folding-layout/run_bank_aware_layout.py`. The BA2 construction mirrors
`banking()` in `simulations/parameterized_bb/run.py` (BA2 branch only; weights 3/3/5, balance 0.25, locality 0).
Graphs come from `results/gari-same-stim-adapter/graph_cache/` (frozen p=0.003 Gross circuit):
`canonical` = 1,728 x 67,752 DEM graph; `expanded` = GARI expanded matrix (18,432 x 84,456);
`dxz` = rows 0..1727, cols 0..16703 of the expanded matrix (GARI's D_X and D_Z serial core), plus `dx` and `dz` separately.
The block slicing was checked in the script: no entry of those rows lies outside the slice.

| graph | checks | variables | edges | max check deg | mean check deg | max var deg |
|---|---:|---:|---:|---:|---:|---:|
| canonical | 1,728 | 67,752 | 391,320 | 242 | 226.5 | 9 |
| expanded | 18,432 | 84,456 | 193,248 | 35 | 10.5 | 7 |
| dxz | 1,728 | 16,704 | 57,744 | 35 | 33.4 | 6 |
| dx | 792 | 7,920 | 27,072 | 35 | 34.2 | 6 |
| dz | 936 | 8,784 | 30,672 | 35 | 32.8 | 6 |

## Validation gate (passed 6/6, exact)
The same code reproduces your archived Gross numbers before any new-graph result is trusted:

| layout | P | modeled cycles | reference | match |
|---|---:|---:|---|---|
| original | 2 | 7,205,045 | testbench folding_original P sweep (Gross, 1 shot) | True |
| original | 4 | 4,758,697 | archived final-software-model-summary | True |
| original | 8 | 3,198,386 | testbench folding_original P sweep (Gross, 1 shot) | True |
| ba2 | 2 | 6,725,893 | 14 Sep update, BA2 P sweep (script not identified) | True |
| ba2 | 4 | 4,283,590 | archived BA2 result | True |
| ba2 | 8 | 2,842,924 | 14 Sep update, BA2 P sweep (script not identified) | True |

The two BA2 rows at P=2 and P=8 come from your 14 Sep update; the generic BA2 builder reproduces them exactly, so BA2 is not P=4-specific.
A separate recomputation of every total from the model's formulas (fixed + chunk + retry terms) matched all 30 rows.

## Results (cycles = one iteration + relay init)
| graph | P | original | BA2 | BA2 change | retry share of cycles |
|---|---:|---:|---:|---:|---|
| canonical | 2 | 7,205,045 | 6,725,893 | -6.7% | 11.1% → 4.7% |
| canonical | 4 | 4,758,697 | 4,283,590 | -10.0% | 19.0% → 10.0% |
| canonical | 8 | 3,198,386 | 2,842,924 | -11.1% | 21.5% → 11.7% |
| expanded | 2 | 4,746,842 | 4,441,006 | -6.4% | 9.6% → 3.4% |
| expanded | 4 | 3,659,051 | 3,399,916 | -7.1% | 12.5% → 5.9% |
| expanded | 8 | 3,033,530 | 2,849,095 | -6.1% | 10.6% → 4.9% |
| dxz | 2 | 1,212,310 | 1,148,791 | -5.2% | 9.5% → 4.5% |
| dxz | 4 | 834,801 | 767,260 | -8.1% | 15.9% → 8.5% |
| dxz | 8 | 636,904 | 591,271 | -7.2% | 14.4% → 7.8% |

## What this says (my reading; check it)
1. **BA2's gain depends on the graph.** Canonical Gross: -6.7% / -10.0% / -11.1% at P=2/4/8. On GARI's D_X+D_Z block: -5.2% / -8.1% / -7.2%, and on the expanded graph -6.4% / -7.1% / -6.1%. On GARI-structured graphs it peaks at P=4 instead of growing with P.
2. **Little bank-conflict cost is left.** After BA2, retries are 7.8-8.5% of cycles on D_X+D_Z (P=4/8) and 4.9-5.9% on the expanded graph. A perfect assignment could remove at most that.
3. **Fixed per-node cost dominates on these graphs.** The model charges 14 cycles per variable plus 17 per check regardless of P. On D_X+D_Z that is 34% of BA2 cycles at P=4 and 45% at P=8; on the expanded graph 44% and 53% (canonical: 23% and 34%).
4. **Versus a GARI-style streaming pass.** The analytic bound (sum of ceil(check degree / P), one pass over D_X+D_Z) is 29,664 / 14,904 / 8,208 cycles at P=2/4/8, and exactly 1,728 at P=35, which equals GARI's reported cycles per iteration. The folded model is 39x / 51x / 72x above that bound. This is not a fair speedup estimate: our schedule is a three-pass flooding iteration with a serial per-variable controller, GARI's is a serial layered schedule. It does show where the gap comes from: per-variable controller cost, not bank conflicts. On D_X+D_Z, 14 x 16,704 = 233,856 cycles of per-variable cost alone is about 16x the entire one-pass bound at P=4.

## Not established here
- Cycles per iteration is not latency: iteration counts differ (GARI native mean about 3.4 at p=0.002 per your reproduction; Relay-BP counts are in other folders) and Fmax is unknown.
- Our model runs flooding BP on the expanded graph; GARI runs a different algorithm and schedule on D_X/D_Z with U/V in a separate parallel unit. Same graph, different machine.
- GARI's 45 tiles versus the graph's max check degree of 35 is unexplained (the paper's circuit is p=0.002; this graph is p=0.003).
- The ideal-streaming column is analytic, not a GARI measurement. No confidence intervals apply; the model is deterministic.

## Reproduce
From the project directory (writes only to a fresh folder):
```sh
python -B results/gari-folding-comparison-step1/run_folding_on_gari_graphs.py --output results/gari_folding_step1_rerun
```
Takes about 90 s. `provenance.json` records input hashes and library versions; its `command` field shows the sandbox path used for this run.
