# Folding (bank-assignment) heuristics compared on the Gross decoder graph

Evidence class: MODELED (static graph structure, structural cycles). No decoding outcomes, no FPGA numbers.
Reproduce from the project directory: `python3 results/folding-heuristics-extended/run_orderings.py` (about 30 s).

## What this is
The P=4 folding is a 4-colouring problem: assign every variable and every edge to one of 4 banks so that items
accessed in the same request land in different banks. The heuristic is a greedy weighted colouring; what varies
between heuristics is the **order** in which items are coloured. The orders follow the heuristic families analysed in
Ravi and Lloyd, J. Comput. Syst. Sci. 46 (1993): largest-degree first, least-degree first, smallest-last, DSATUR, random.
All use the same cost rule and the same exact P=4 evaluator as `results/heuristic-baselines`.
The score is what the folding costs in the decoder: retries (bank collisions) and structural cycles per pass.

## Results (Gross [[144,12,12]], P=4, one pass over the graph)
| Heuristic (colouring order) | Retries | vs modulo | Structural cycles | vs modulo |
|---|---|---|---|---|
| plain modulo (no heuristic) | 336,291 | 0 | 4,758,697 | 0 |
| largest-degree first (this is BA1) | 142,612 | -57.6% | 4,283,728 | -10.0% |
| least-degree first | 154,819 | -54.0% | 4,320,349 | -9.2% |
| smallest-last | 156,951 | -53.3% | 4,326,745 | -9.1% |
| DSATUR | 160,908 | -52.2% | 4,338,616 | -8.8% |
| random order (2 seeds) | 164,141 / 164,661 | -51.2% | 4,348,311 / 4,349,871 | -8.6% |

## Findings
- The largest-degree-first order (BA1) is the best of the orderings tried. It reproduces the earlier
  `heuristic-baselines` BA1 row exactly (142,612 retries), which checks the setup.
- Every colouring order removes at least 51% of retries against plain modulo, so the main gain comes from
  conflict-aware assignment, not from the choice of order.
- The order matters a little: best versus random is 13% fewer retries (142.6k vs 164.1k).
- Retries are a minority of the total cycles, so cycles move by 9% to 10% only. The folding heuristic cannot remove
  the dominant cost, which is the one request per cycle memory channel.
- Note the contrast with `results/folding-heuristics-measurement`: for finding a large conflict-free set the least-degree rule
  wins, but for colouring with 4 banks the largest-degree-first rule wins. They are different problems.

## Limits
- Only the order of a greedy colouring was varied; the cost rule and the evaluator are unchanged.
- Single run per rule (random: 2 seeds). No optimal solution or lower bound on retries is known, so no folding
  ratio against OPT can be given (OPT is NP-hard).
- Modeled structural cycles, not FPGA time.
