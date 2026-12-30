# Per-decode logical-consistency check for GARI at p = 0.001 to 0.005

Evidence class: measured-software.

Method: for the first 300 shots of each 10,000-shot sample (single member, seed 1), the adapter's decode routine was run with each p's own llr. The routine asserts that the canonical logical action (L x correction) equals the native output (l_dz x candidate). The outcome (converged and logical correct) was also compared with the saved per-shot CSV.

| p | Shots | Assertions passed | Assertions failed | Converged | Agree with saved CSV | Full syndrome satisfied |
|---|---|---|---|---|---|---|
| 0.001 | 300 | 300 | 0 | 300 | 300 | 191 |
| 0.002 | 300 | 300 | 0 | 300 | 300 | 147 |
| 0.003 | 300 | 300 | 0 | 299 | 300 | 118 |
| 0.004 | 300 | 300 | 0 | 297 | 300 | 65 |
| 0.005 | 300 | 300 | 0 | 289 | 300 | 47 |

Result: no assertion failed and the saved outcomes were reproduced exactly on all 1,500 shots, so the logical mapping used for p other than 0.003 is consistent. The full-syndrome column repeats the earlier finding that GARI's native stopping rule checks only the Z-detector rows; it is not an error count.

Limits: 300 shots per p (not all shots); circuits of each p were hashed (SHA-256) and match their independent copies, each p distinct.

Files: gari_decode_assertion_check.json, gari_assert_check.py.
