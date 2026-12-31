# GARI vs Relay-BP same-basis gates and paired result (2026-12-29)

Evidence: measured-software. Panel: `results/circuit-level-multiseed/paired_samples.npz` (640 shots, 5 seeds x 128, p=0.003, Gross circuit, frozen by SHA-256). Both decoders consume the same stored syndromes; labels are used only for scoring.

## Gates (independent re-check, `adapter_gate_results.json`)
| Gate | Result |
|---|---|
| Original GARI reproduced (earlier, gari-native-reproduction) | PASS_WITH_WARNINGS |
| circuit / DEM / sample-panel / graph-cache SHA-256 match manifests | PASS |
| H (1728x67752, 391,320 incidences) and L (12x67752) re-derived with stim from the frozen circuit equal the cached matrices | PASS |
| Expanded matrix 18432x84456; fault groups A/B/Y = 7920/8784/51048 partition all 67752 faults; A pure-X, B pure-Z, Y mixed; L is zero on A; top block of expanded matrix equals D_A, D_B | PASS |
| No-hidden-error: adapter `decode()` takes only the raw syndrome (read of gari_adapter.py: no labels, error samples, retries) | PASS (code read) |
| Logical mapping: adapter asserts canonical L x correction equals GARI's native l_dz output on every decode; 640 decodes completed with no assertion error | PASS |
| Re-sampling the circuit with current stim reproduces the stored panel | NO (stim 1.16 vs stored 1.15). Irrelevant to the comparison because both decoders read the stored bytes. |
The adapter gate is therefore met; the matched audit's "NOT_READY" in gari-relaybp-matched-audit predates the adapter.

## Paired per-shot result, 640 shots (`paired_gari_relay_640.csv`)
| Relay-BP config | Relay failures (95%) | Relay non-converged | Relay mean/median iterations | GARI failures, native predicate | Shots only Relay fails / only GARI fails / both |
|---|---|---|---|---|---|
| high_success (S=1,R=32) | 1 (0.03-0.88%) | 0 | 102.2 / 70 | 2 (0.09-1.13%) | 1 / 2 / 0 |
| balanced (R=16) | 2 (0.09-1.13%) | 2 | 65.5 / 31 | 2 | 2 / 2 / 0 |
| low_latency (R=4) | 18 (1.79-4.40%) | 18 | 48.1 / 31 | 2 | 17 / 1 / 1 |
| rescue_efficiency (R=4) | 21 (2.16-4.96%) | 20 | 76.5 / 70 | 2 | 20 / 1 / 1 |
GARI: 7.64 mean iterations (median 5). At this p, the high_success and balanced Relay configs and GARI are statistically indistinguishable (1-2 failures in 640); failures fall on different shots.

## Predicate caveat (both predicates reported)
GARI's native early stopping only checks the Z-detector rows. Under Relay-BP's predicate (all 1,728 detectors satisfied AND logical match), GARI succeeds on only 243 of 640 shots: 397 failures (62%, Wilson 58.2-65.7%). 395 of the 638 natively converged shots do not satisfy the full syndrome. For a Z-memory logical, GARI's native predicate is the one its design targets; Relay-BP satisfies the stricter full-syndrome condition. Neither row should be called "the" accuracy: report both and state which predicate each paper uses. No claim here that either decoder is better overall.
Not covered: other p values, GARI ensembles (24-member run exists only as a modeled approximation), iterations are native units (GARI sweep over its D_X/D_Z graph vs Relay-BP flooding passes).
