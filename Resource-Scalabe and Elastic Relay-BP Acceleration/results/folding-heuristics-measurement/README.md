# Measuring folding heuristics on the decoder graphs

Run: `python3 results/folding-heuristics-measurement/measure.py` from the project directory.

Method taken from Ravi and Lloyd, "Graph Theoretic Analysis of PLA Folding Heuristics",
J. Comput. Syst. Sci. 46, 326-348 (1993).

## How the paper measures a heuristic
- A PLA is a matrix: rows = product terms, columns = inputs/outputs. Folding lets two columns share one
  physical column if they are not personalized on the same row.
- Intersection graph: one node per column; an edge when two columns share a row (they cannot fold).
- A heuristic is scored by its **folding ratio** = (size of the optimal folding set) / (size the heuristic
  finds), worst case over all graphs with n nodes. Smaller is better; a constant ratio is a "good" heuristic.
- Heuristic family MODEL: ARBITRARY, MAX-MAX, MIN-MIN, MIN-MIN/MAX variants, plus INDFOLD (independent set
  via NHOOD: repeatedly take the least-degree node, delete its neighbours) and LOG.
- Proven bounds: any maximal folding: n/2 - 1 (arbitrary graphs); MIN-MIN: (n-1)/3; INDFOLD on degree-d
  graphs: d+1; any maximal folding on degree-d graphs: (d+2)/2; planar graphs: MIN-MIN < 4.

## Mapping to the decoder (an analogy, stated plainly)
- Columns = faults (variables), rows = checks (detectors); the PLA matrix is the check matrix H.
- Two faults conflict if they share a check. The conflict graph is H^T H.
- A set of mutually non-conflicting faults can be processed together (by P lanes, or in P banks) with no
  check collision. The paper's INDFOLD core (NHOOD independent set) finds such sets.
- NOT implemented: the paper's full folding-pair model with row permutation and alternating-cycle checks.
  Only the independent-set part was measured here.

## Results (`indep_set_measure.json`, `measure.py`)
| Graph | n faults | checks | max conflict degree | NHOOD guarantee n/(d+1) | MIN (NHOOD) | ARBITRARY | MAX |
|---|---|---|---|---|---|---|---|
| [[18,..]] test | 1,800 | 54 | 1,102 | 1.6 | 34 | 17 | 11 |
| [[72,12,6]] | 16,164 | 432 | 1,649 | 9.8 | 209 | 114 | 69 |
| Gross [[144,12,12]] | 67,752 | 1,728 | 1,661 | 40.8 | 709 | 432 | 271 |

Numbers are sizes of conflict-free fault sets found (bigger is better). Ordering is the same on all three
graphs, as the paper predicts: least-degree first (NHOOD) is best, random is second, largest-degree first
is worst. On Gross, NHOOD finds 709 mutually conflict-free faults against a worst-case guarantee of 40.8.

## Limits
- Optimal is NP-hard, so a true folding ratio cannot be computed; the cheap upper bound used here
  (checks / minimum fault degree = 1,728) is loose, so no ratio against OPT is claimed.
- One random order (seed 0) for ARBITRARY. Single run per rule.
- Software measurement on the decoding graphs; nothing about cycles or hardware.
