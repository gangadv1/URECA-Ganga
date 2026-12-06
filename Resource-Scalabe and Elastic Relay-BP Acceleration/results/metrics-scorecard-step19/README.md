# Step 19 – all-metrics scorecard (latency, accuracy, speed, memory)
`build_scorecard.py` -> `scorecard.csv`, `hybrid_summary.json`. Clock 274 MHz is GARI's paper clock, applied to every design as an ASSUMPTION (Relay-BP has no synthesized Fmax).
GARI cycles = measured software iterations x 1,738 cycles/iter (paper). Accuracy: Wilson 95% CI.
Key facts: GARI-1 p=0.005 10k shots: 391 fail (3.91%); GARI-24 approx: 80 fail (0.80%, 75 non-converged + 5 converged-wrong); hybrid (Relay-BP layered N=2 on the 75): 45 rescued -> 35 fail (0.35%, CI 0.25-0.49%).
Correction: earlier "GARI 231k cycles" used a discredited iteration count (133.7); real mean is 7.6 iters at p=0.003 (13.2k cycles) -> Relay-BP gap is much larger than the old 2-3x.
Paper-reported GARI: 1 core VU29P 122,393 LUT / 111,697 FF / 704 BRAM36 (7.5%/3.5%/26%); 3-core VCU19P 381,698 LUT / 2,121 BRAM; 7.16 µs/decode (24 members, 1.13 iters), 14.4 µs single (2.28 iters).
Hybrid caveat: GARI-24 shots are a seed-sequential approximation; Relay alpha tuned on earlier shots; Relay latency modeled, not synthesized; 24 cores = 8 devices.
