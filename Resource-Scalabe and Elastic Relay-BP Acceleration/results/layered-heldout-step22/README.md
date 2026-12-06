# Step 22: held-out check of layered Relay-BP (MEASURED-SOFTWARE)

Variant: layered schedule, alpha 28/32, natural check order (`layered_core.py` = the step-14 decoder, unchanged). Not bit-exact to IBM Relay-BP.
Data: 512 shots never used for tuning (paired_samples.npz seeds 0-3 shots 32-127, plus seed 20260813 shots 0-127), 2 engines each, p=0.003.
Tuning used only seeds 0-3 shots 0-31. Run: `RBP_ROOT=<repo> ALPHA=28 python3 run_heldout.py out` (resumes; needs numba, pandas).

| | shots | logical failures | 95% Wilson CI | non-converged | iterations (converged): mean / median |
|---|---|---|---|---|---|
| N=1 (engine 0) | 512 | 1 (0.20%) | 0.03-1.10% | 1 | 71.4 / 25 |
| N=2 (first success) | 512 | 0 (0.00%) | 0.00-0.74% | 0 | 60.0 / 26 |

- No converged-but-wrong decode (syndrome-valid logical errors = 0).
- Iteration counts match the tuning set (69.8 / 60.5), so no sign of overfitting.
- Not shown: a flooding Relay-BP baseline on these shots (the archived flooding run covers only the 128 tuning shots, 125/128 converged at N=1).
  So this does not yet show layered is more accurate than flooding, only that it is accurate on fresh data.
- 512 shots at p=0.003 cannot resolve a logical error rate below about 0.5%; a real LER claim needs thousands of shots.
