# Shared engine pool: fixed-N vs hedged (elastic) launch

Evidence class: MODELED cycles (queue simulation on archived per-shot, per-engine results, 128 shots x 16 engines). Not FPGA time, not synthesized.
Reproduce: `python3 results/elastic-ensemble-hedging/pool_policy_sim.py results/n-scaling-canonical/per_shot_results.csv results/elastic-ensemble-hedging/pool_policy_sweep.csv`

Setup: a pool of E engines (8 or 16) serves shots arriving as a Poisson stream (0.5 to 8 per Gcycle; 20,000 shots per point, first 10% dropped, one seed).
Fixed N = a shot waits until N engines are free and holds them to the first success. Hedge k@T = a shot takes one engine, and if not done after T
grabs up to k-1 idle engines (never ahead of waiting shots). T = pooled engine median (287M) or p75 (652M). Latency = wait + decode. Engines are
resampled from random columns, so single-engine mean here is 646M (pooled), not the 727M of engine 0 used earlier.

## Result (p99 latency in Mcycles; "x" = queue unstable, utilisation about 1)
| Pool | Load /Gcycle | best fixed N | hedge k=4@p50 | hedge k=8@p75 |
|---|---|---|---|---|
| 8 | 0.5 | N=8: 1,142 | 2,031 | 1,751 |
| 8 | 2 | N=4: 1,999 | 2,261 | 2,528 |
| 8 | 4 | N=2: 2,782 | 2,726 | 2,992 |
| 8 | 6 | N=2: 3,354 | 4,006 | 4,036 |
| 8 | 8 | N=1: 6,559 (N=2 6,767) | 4,773 | 4,789 |
| 16 | 2 | N=8: 1,026 | 1,999 | 1,573 |
| 16 | 6 | N=4: 1,876 | 2,131 | 1,942 |
| 16 | 8 | N=4: 2,082 | 2,354 | 2,467 |

## What it shows (honest reading)
- Fixed N must be re-tuned to the load: N=8 collapses above about 3 shots/Gcycle on 8 engines, N=4 above about 5. Hedged launch never collapsed in this grid
  and stayed within about 20% of the best fixed N at p99 across the 8-engine loads, and 27% better than the best fixed N at the heaviest load (8 engines, 8/Gcycle).
- It does NOT dominate: at light load, or with 16 engines, a correctly chosen fixed N has equal or lower p99 (e.g. 16 engines, load 8: fixed N=4 2,082 vs hedge 2,354 to 2,467),
  although hedging has lower mean there (464 to 514 vs 504).
- So the defensible claim is "one launch rule that needs no retuning as load varies", not "lower latency". Standalone this is a modest contribution.
- Limits: one seed, 128 source shots (tails rest on few shots), instant cancellation, engines independent, a failed engine held until job end, arrival process Poisson (real syndrome
  streams are periodic and deadline-bound; a deadline-miss metric was not simulated), no area change (peak engines still equals the pool size).

## Shared static graph memory (ANALYTICAL, not synthesized, BRAM port limits unchecked)
About 15.4M of 32.3M memory bits per engine are static graph data (about 430 of about 1,010 BRAM36-eq). Sharing it would cost about 1,010 - 430 = 580 BRAM per extra engine
(an earlier message said 530; 580 is the figure consistent with 430). Pool of 8: 8,080 -> about 5,070 (-37%). Pool of 16: 16,160 -> about 9,710 (-40%).
