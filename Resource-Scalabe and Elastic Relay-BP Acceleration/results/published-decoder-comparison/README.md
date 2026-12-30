# Comparison with published qLDPC decoders (as published, not same-basis), 2026-12-30
Evidence classes: measured-software (ours, GARI on our shots), modeled (our cycles), published (numbers as each paper states them).
Our points: Z-memory, gross code, 12 rounds, per-shot converted to per-round with the GARI paper's Eq. 7: (1-(1-2L)^(1/12))/2. See our_points_per_round.csv.
Published values were taken from paper text (arXiv HTML). Curves are figures and were not read as numbers.

## Logical error rate per round
| Decoder | p | value | source / basis |
|---|---|---|---|
| Layered (ours) | 0.003 | 1.9e-4 (9.7e-5 to 3.8e-4) | 8 of 3500 shots |
| Flooding (ours) | 0.003 | 1.7e-4 (8.1e-5 to 3.5e-4) | 7 of 3500 shots |
| GARI, our run | 0.003 | 2.6e-4 (7.2e-5 to 9.5e-4) | 2 of 640 shots, native stop rule |
| BP1000-OSD10 | 0.003 | 2.11e-4 per round | Wang et al., HPCA 2026, doi 10.1109/HPCA68181.2026.11408621 |
| Relay-BP-5 XYZ | 0.003 | 1.10e-5 per cycle (PriorTilt paper); 7e-6 (Relay-BP paper, definition not stated) | arXiv 2611.13373; arXiv 2506.01779 |
| Relay-BP-1 XZ | not stated | 1.09e-4 per cycle | arXiv 2611.13373 |
| PriorTilt XYZ | 0.003 | 1.04e-5 per cycle | arXiv 2611.13373 |
| GARI-NMS x24 ensemble | 0.001 | 6.70e-9 +- 1.93e-9 per round | Maan et al., doi 10.1038/s41467-026-70556-3 |
| Min-sum BP (18,060 it.) / PriorTilt | 0.001 | 1.27e-5 / 2.08e-8 | arXiv 2611.13373 |
| Beam search width 64 | 0.001 | 17x lower than BP-OSD (ratio only) | arXiv 2512.07057 |

## Iterations and cycles
| Design | mean iterations | cycles/iteration | cycles/decode | source |
|---|---|---|---|---|
| GARI multi-core, p=0.001 | 2.28 (1), 1.13 (x24) | 1,728 at 274 MHz | ~3,950 / ~1,960 | arXiv 2605.01035 |
| IBM Relay-BP FPGA, p=0.001 | ~20 (text also says <10) | 6 FPGA cycles (24 ns, 4 ns cycle) | ~120 (~480 ns per 12 rounds) | arXiv 2510.21600 |
| GARI, our run, p=0.003 | 7.64 | 1,738 | ~13,300 | measured-software |
| Layered (ours) | 85 | modeled | 621 thousand (N=1, W=256) | modeled |
| Flooding (ours) | 132 | 1.38 million modeled | hundreds of millions | modeled |

## Limits
At p=0.001 we saw 0 of 512 failures (upper bound 6.3e-4 per round), so we say nothing about published 1e-5 to 1e-9 values. Our config uses 32 legs versus 301/601 in the Relay-BP papers. Definitions differ across papers (per round vs per cycle, X+Z vs Z only, stopping rule). No ranking is claimed. Diversity decoding and FEED were not read. BP-SF and beam search give ratios only.
