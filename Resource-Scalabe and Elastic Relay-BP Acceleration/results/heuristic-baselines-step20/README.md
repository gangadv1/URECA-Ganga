# Step 20: bank-assignment baselines vs BA2 (MODELED)

Evidence class: modeled. Static graph structure, exact P=4 folding evaluator reused unchanged from
`results/bank-aware-folding-layout`. No decoding outcomes, no FPGA numbers. Gross [[144,12,12]] circuit graph.
Reproduce: `python3 run_baselines.py` (needs numpy, scipy). Nothing in older result folders was modified.

| Layout | Retries | vs modulo | Structural cycles | vs modulo |
|---|---|---|---|---|
| plain modulo (original IDs) | 336,291 | 0 | 4,758,697 | 0 |
| random (5 seeds) | 410,771-412,067 | +22% | 4.99M | +4.9% |
| degree round-robin | 414,408 | +23.2% | 4,993,048 | +4.9% |
| greedy load balance | 414,408 | +23.2% | 4,993,048 | +4.9% |
| BA1 (conflict-aware) | 142,612 | -57.6% | 4,283,728 | -10.0% |
| BA2 (conflict + balance) | 142,566 | -57.6% | 4,283,590 | -10.0% |

Findings
- Load balance alone does not help: it is slightly worse than plain modulo, about the same as random.
  Conflict awareness is what removes retries.
- Plain modulo is already better than random, so the builder's ID order has some locality.
- BA2 removes 57.6% of retries but only ~10% of structural cycles; retries are a minority of total cycles.
- BA1 and BA2 are nearly identical here, so the balance term adds almost nothing on this graph.
- degree_roundrobin and greedy_load_balance give identical results. Edge work is constant (all 2.0), so both reduce to
  id mod 4 on edges; on faults they coincide too (checked only via equal totals, not per-item).
- GARI-style folding is NOT included: GARI processes one check per cycle (layered), with no bank-conflict structure,
  so this evaluator cannot model it. It needs a separate datapath comparison.
