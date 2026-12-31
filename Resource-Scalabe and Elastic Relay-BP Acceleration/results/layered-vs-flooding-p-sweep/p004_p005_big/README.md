# Larger shared-sample run at p = 0.004 and p = 0.005

Evidence class: measured-software (software model of Relay-BP, fixed-point b=18, g=4, M=16, 32 gamma legs, alpha 28 layered / 32 flooding) and GARI official single-member routine on the same shots. No RTL, no Vivado, no seconds.

Samples (same shots fed to all decoders; small earlier sample + new larger sample, independent seeds, pooled):
- p = 0.004: 120 shots (seed 20270104) + 1,500 shots (seed 20270114) = 1,620
- p = 0.005: 30 shots (seed 20270105) + 500 shots (seed 20270115) = 530

Failure = not converged OR logical mismatch. N=1 = engine 0. N=2 = engine with fewest iterations among converged engines (proxy for first finish). GARI k1 = single member; k24 = first converged of 24 seeds (approximation of the official ensemble). Wilson 95% intervals. Graph reuse: p != 0.003 uses the p = 0.003 graph with llr rebuilt from each p's fault probabilities (checks in results/gari-multi-p-runs/).

| p | Decoder | Shots | Failures | Rate % | 95% CI % | Per million shots |
|---|---|---|---|---|---|---|
| 0.004 | GARI single (k1) | 1620 | 8 | 0.49 | 0.25-0.97 | 4,938 |
| 0.004 | Layered N=1 | 1620 | 14 | 0.86 | 0.52-1.45 | 8,642 |
| 0.004 | Flooding N=1 | 1620 | 33 | 2.04 | 1.45-2.85 | 20,370 |
| 0.004 | GARI ensemble (k24) | 1620 | 0 | 0.00 | 0.00-0.24 | 0 (below ~2,300) |
| 0.004 | Layered N=2 | 1620 | 7 | 0.43 | 0.21-0.89 | 4,321 |
| 0.004 | Flooding N=2 | 1620 | 18 | 1.11 | 0.70-1.75 | 11,111 |
| 0.005 | GARI single (k1) | 530 | 19 | 3.58 | 2.31-5.53 | 35,849 |
| 0.005 | Layered N=1 | 530 | 29 | 5.47 | 3.84-7.75 | 54,717 |
| 0.005 | Flooding N=1 | 530 | 95 | 17.92 | 14.89-21.42 | 179,245 |
| 0.005 | GARI ensemble (k24) | 530 | 6 | 1.13 | 0.52-2.45 | 11,321 |
| 0.005 | Layered N=2 | 530 | 15 | 2.83 | 1.72-4.62 | 28,302 |
| 0.005 | Flooding N=2 | 530 | 58 | 10.94 | 8.56-13.89 | 109,434 |

Same-shot agreement (exact two-sided sign test on discordant shots):
- p=0.004: layered N=1 vs GARI k1: both 1, only layered 13, only GARI 7 (p=0.26, not distinguishable). Layered vs flooding N=1: only layered 11, only flooding 30 (p=0.004). Layered N=2 vs GARI k24: only layered 7, only GARI 0 (p=0.016).
- p=0.005: layered N=1 vs GARI k1: both 9, only layered 20, only GARI 10 (p=0.10). Layered vs flooding N=1: only layered 8, only flooding 74 (p<0.001). Layered N=2 vs GARI k24: only layered 10, only GARI 1 (p=0.012).
- Converged-but-wrong at N=2: p=0.004 layered 4, flooding 2; p=0.005 layered 3, flooding 1.

Mean / median iterations at N=1: p=0.004 layered 141/94, flooding 266/128, GARI 14.2/7; p=0.005 layered 321/144, flooding 684/344, GARI 38.7/13. (Different iteration definitions; not a speed comparison.)

What this says, as measured: at p=0.003 layered and flooding were level (8 vs 7 failures in 3,500); at p=0.004 and 0.005 layered fails clearly less often than flooding. GARI is at or below our layered decoder at every p tested: single-member differences are not statistically clear at these sizes, but the GARI ensemble beats our N=2 at both p. This does NOT show that our decoder beats GARI.

Limits: GARI ensemble is our 24-seed approximation; p=0.005 sample is only 530 shots; graph reuse across p; cycles are not seconds; no Fmax.

Files: sweep_p004_p005_pooled_summary.csv, sweep_p004_pooled_per_shot.csv, sweep_p005_pooled_per_shot.csv.
