# Step 23: does exploiting syndrome sparsity cut Relay-BP work? (MEASURED-SOFTWARE work counts)

Question: only about 181 of 1,728 detectors fire per shot. Can we skip checks that do not matter and save work?
Decoder: the step-22 layered Relay-BP (alpha 28/32), imported unchanged. Work = edges processed in check passes (full = iterations x 391,320).
Data: engine 0 of the first 128 step-22 held-out shots (seed 0 shots 32-127, seed 1 shots 32-63). Baseline mean 68.0 iterations, median 37.
Not bit-exact variants are approximations; they are reported with accuracy next to work. Hardware cost of tracking "dirty" state is NOT counted.

## A. Active set from the fired detectors outward (run_active_set.py)
Check active if its syndrome is 1 or a neighbouring fault belief moved more than delta from its prior; stays active for the leg.

| delta | converged | iterations (mean, base 68.0) | work vs layered |
|---|---|---|---|
| 0 | 100% | 67.7 | 0.995 (activity spreads to 100% of checks) |
| 4 | 99.2% | 79.9 | 1.17 |
| 16 | 99.2% | 124.1 | 1.78 |
| 64, 256 | did not finish in time (non-converging shots) | | |
| fired checks only | 0% (16 shots) | 1940 | n/a |
Result: NO saving. Activity reaches the whole graph within a few iterations; skipping quiet checks removes their small positive messages and slows convergence.

## B. Lazy: skip a check whose inputs have not moved more than delta since it last ran (run_lazy.py)

| delta | iterations identical to layered | converged | logical correct | work vs layered (all / easy<=25 it / hard) |
|---|---|---|---|---|
| 0 (bit-exact) | 100% | 100% | 100% | 0.932 / 1.00 / 0.927 |
| 4 | 76% | 100% | 100% | 0.860 / 1.00 / 0.850 |
| 16 | 31% | 100% | 100% | 0.743 / 2.08 / 0.648 |
| 64 | did not finish in 80 s | | | |

Takeaway: exact skipping saves about 7%; approximate skipping saves about 14-26% but changes iteration counts and makes easy shots slower at delta 16.
No large factor. n=128 shots, so small accuracy differences are not resolved (a failure rate under about 3% cannot be seen).
Prior LLR integers are only 5-9, so delta 16 is about two prior units.
Run: `RBP_ROOT=<repo> python3 run_lazy.py out DELTA 128` ; `python3 summarize.py 'out/lazy_delta*.csv'`.
