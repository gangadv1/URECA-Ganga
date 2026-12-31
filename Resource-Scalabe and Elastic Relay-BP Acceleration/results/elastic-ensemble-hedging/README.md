# Elastic (hedged) launch of Relay-BP engines

Evidence class: MODELED cycles from archived per-shot, per-engine results (`results/n-scaling-canonical`, 128 shots x 16 independent engines).
Not FPGA time, not synthesized. Reproduce: `python3 results/elastic-ensemble-hedging/hedge_policy_eval.py`. Output: `hedge_policy_results.csv`.

## Idea
Today N engines all start together (fixed N). Most shots converge quickly (engine-0 median 287M cycles) and only a minority are hard
(the tail goes to billions of cycles). Instead: start ONE engine; only if it has not succeeded after a hedge delay T, launch k-1 more.
First success wins and cancels the rest. This is the "hedged request" technique for tail latency in distributed systems, applied to relay legs.
Engines are released as soon as a shot ends, so a pool shared across decoding jobs spends far less engine time per shot.

## Results (128 shots; fixed rows reproduce the earlier N-scaling numbers)
| Policy | Peak engines | Mean (M cycles) | p95 | Max | Engine-cycles per shot (M) |
|---|---|---|---|---|---|
| fixed N=2 | 2 | 471 | 1,456 | 4,724 | 943 |
| fixed N=4 | 4 | 376 | 1,047 | 2,067 | 1,503 |
| fixed N=8 | 8 | 301 | 493 | 697 | 2,410 |
| hedge k=8 after p50 (287M) | 8 | 389 | 744 | 984 | 1,446 |
| hedge k=8 after p75 (691M) | 8 | 467 | 1,147 | 1,387 | 1,068 |
| hedge k=4 after p75 | 4 | 516 | 1,492 | 2,758 | 921 |

- At the same engine work as fixed N=4 (1,446 vs 1,503), hedge k=8 after p50 has 29% lower p95 (744 vs 1,047) and 52% lower max (984 vs 2,067),
  with a mean only 3.5% higher (389 vs 376).
- Hedge k=8 after p75 matches fixed N=2's mean (467 vs 471) with 21% lower p95 (1,147 vs 1,456) for 13% more engine work (1,068 vs 943).
- Smaller hedges (k=2 or 4, late delay) do not beat fixed N at the same work: they mostly save work, not tail.

## What this does and does not give
- It saves engine TIME, not engine AREA: peak engines still equals k, so the memory (about 1,010 BRAM per engine) is still provisioned.
  The benefit is real only if the engines are shared across decoding jobs (a pool) or if energy per shot matters. A pool/queue
  simulation with arrival rates has NOT been done.
- Delays T were taken from the same 128 shots (in-sample), cancellation is instant, and the tail rests on a handful of shots.
- Independence of engines is as archived; no new decoding was run.
- Novelty is not checked: this is a design idea and a first measurement, not a literature-checked claim.
