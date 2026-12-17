# Folding ratio of the paper's heuristics, measured on small instances of the decoder graph

Evidence class: software measurement on small sub-instances cut from the Gross [[144,12,12]] fault/check graph.
Method: Ravi and Lloyd, "Graph Theoretic Analysis of PLA Folding Heuristics", J. Comput. Syst. Sci. 46 (1993).
Run: `python3 results/folding-ratio-small-instances/folding_ratio.py <edge_lists.npz> <out.json>`
(use `graphs/generated/_bb144_regression_test/edge_lists.npz`; about 15 s). Validation: `python3 validate.py`.

## What was done
- Columns = faults, rows = checks (the decoder's check matrix is the PLA). Two columns conflict if they share a check.
- Full folding model: folding pairs (p,q), implementable iff there is no alternating cycle, i.e. iff a row order exists.
- OPT = exact optimal folding set (branch and bound, exact for these n).
- Heuristics: the paper's MODEL family (ARBITRARY, MAX-MAX, MIN-MIN, MIN-MAX, MAX-MIN; ties broken at random,
  5 runs averaged) and INDFOLD (independent set by least degree, paired arbitrarily).
- Score = folding ratio = OPT / (size found). 1.00 is perfect; bigger is worse. The table gives the mean over
  the instances and, in brackets, the worst instance seen (the paper's score is the worst case over all graphs).
- Instances: 60 per size. Each takes n faults from the neighbourhood of 3 to 5 connected checks, so the conflict
  graph is non-trivial (about 35% of column pairs conflict).

## Results
| n columns | instances | mean OPT | ARBITRARY | MAX-MAX | MIN-MIN | MIN-MAX | MAX-MIN | INDFOLD |
|---|---|---|---|---|---|---|---|---|
| 10 | 60 | 4.8 | 1.11 (worst 1.39) | 1.03 (worst 1.25) | 1.30 (worst 1.82) | 1.07 (worst 1.32) | 1.06 (worst 1.25) | 3.32 (worst 5.00) |
| 12 | 60 | 5.9 | 1.15 (worst 1.43) | 1.05 (worst 1.32) | 1.36 (worst 2.00) | 1.06 (worst 1.30) | 1.07 (worst 1.36) | 3.97 (worst 6.00) |
| 14 | 60 | 6.8 | 1.13 (worst 1.40) | 1.07 (worst 1.35) | 1.35 (worst 1.75) | 1.08 (worst 1.25) | 1.08 (worst 1.46) | 4.54 (worst 7.00) |
| 16 | 60 | 7.7 | 1.11 (worst 1.33) | 1.06 (worst 1.38) | 1.33 (worst 1.75) | 1.07 (worst 1.60) | 1.08 (worst 1.60) | 5.51 (worst 8.00) |

## What it shows
- MAX-MAX, MIN-MAX and MAX-MIN are close to optimal here (mean ratio about 1.03 to 1.08).
- ARBITRARY is slightly worse (about 1.11 to 1.15). MIN-MIN is clearly worse (about 1.3 to 1.36, worst 2.0).
- INDFOLD is by far the worst (mean 3.3 to 5.5) because it only pairs nodes inside one independent set.
- This matches the paper's message that the heuristics have unbounded worst-case ratios in general, but here the
  observed ratios stay far below the proven worst-case bounds (for example MIN-MIN bound floor((n-1)/3)).
- Note the paper found MIN-MIN has a better worst-case bound than MAX-MAX; the table shows a different order on
  these instances. Observed ratios on a few instances are not the worst case over all graphs.

## Limits
- Exact OPT is only feasible for n up to about 16, so ratios are for small instances, not the full 67,752 columns.
- Instances are sampled neighbourhoods, not every possible graph, so worst ratios here are not worst-case bounds.
- INDFOLD pairs floor(|I|/2) and omits the paper's extra odd-size pairing, so it is slightly pessimistic.
- The alternating-cycle test was checked against the row-permutation definition on 5,392 folding sets: 0 disagreements.
- This is the paper's PLA folding applied by analogy to the decoder; it does not measure decoder cycles.
