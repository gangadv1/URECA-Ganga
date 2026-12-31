# Large p=0.003 run: layered vs flooding Relay-BP (2026-12-30)
Evidence: measured-software. 3,000 fresh shots (stim sample seed 20270113) pooled with the earlier 500 (seed 20270103) = 3,500 shots, both engines, same arithmetic and gamma seeds, alpha 28. Shots numbered 10000+ come from the new batch (column batch = B).
Failure = not converged or logical mismatch. N=2 winner = fewest iterations among converged engines (proxy for first finish).
Result: layered N=1 8/3500 (0.23%, 0.12-0.45), flooding 7/3500 (0.20%, 0.10-0.41); N=2 4 vs 2. Same-shot (N=1): both 2, only layered 6, only flooding 5, exact paired test p=1.0. Mean iterations 85.0 vs 132.5 (1.56x), p99 864 vs 778. No converged-wrong decodes at N=2.
Limits: iterations are not cycles; layered not bit-exact to IBM Relay-BP; resolution about +-0.2 percentage points.
