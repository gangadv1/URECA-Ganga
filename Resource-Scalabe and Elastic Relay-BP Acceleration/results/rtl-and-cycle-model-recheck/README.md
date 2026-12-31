# RTL re-run and cycle-model check, plus published-decoder reference list (2026-12-29)

Evidence class: RTL-simulated (Verilator 5.020, Debian, toy graphs only) and modeled. Not synthesized. No Fmax, LUT, BRAM or power.
Simulator note: the repo's shell scripts call iverilog; iverilog 12.0 gives X outputs on `relay_bp_check_min2_18.sv` (unsupported construct), so every number below was run with Verilator (`--binary --timing`, warnings suppressed). The iverilog-12 failures are simulator incompatibility, not design failures; the original README numbers were also from Verilator (5.049, newer).

## A. RTL vs golden Python reference (bit-exact comparison inside each testbench)
| Test | Result |
|---|---|
| arithmetic18, check_min2_18 primitives | 23/23 and 11/11 pass |
| complete P=4 single engine, 3-node-check small graph, 3 shots | 10 iteration records, failed=0 (mu, marginal, nu, hard decision, convergence, iterations, legs, correction, weight all compared) |
| memory-backed single engine + real memory fabric, stall 0 and 7, 3 shots | 12 iteration records each, failed=0 |
| pipelined single engine + fabric, stall 0 and 7 | 12 iteration records each, failed=0 |
Coverage gap: toy graphs only (20 faults / 76 edges at largest). No RTL decode of the Gross graph. RTL exists only for P=4 (files are *_p4); there is NO P=8 RTL, so RTL-vs-software at P=8 is impossible today (P=8 exists only in the Python/model path). N=2 top not re-run in this session.

## B. Cycle counts, RTL (re-run) vs earlier README
| | Re-run total cycles (shot 0 / 1 / 2) | Earlier README |
|---|---|---|
| original engine, stall 0 | 5862 / 5863 / 2381 | 5,862 |
| original engine, stall 7 | 6280 / 6280 / 2545 | 6,280 |
| pipelined engine, stall 0 | 2877 / 2878 / 1187 | 2,877 |
| pipelined engine, stall 7 | 3238 / 3235 / 1334 | 3,238 |
Reproduced exactly.

## C. Python cycle model vs RTL on the toy graph
`results/pipelined-check-and-convergence-controllers/run_check_conv_model.py` toy calibration:
check original model 229 vs 229, pipelined 99 vs 99; convergence original 280 vs 280, pipelined 106 vs 106 (error 0).
CAUTION: those four "RTL" numbers are hard-coded in the script. Golden testbench totals re-run today are 243, 118, 292, 121, i.e. 12-19 cycles higher, probably testbench start/finish handshake overhead (not verified). So "cycle-exact" holds for the counting convention in the script, not for raw testbench totals. Whole-engine model vs RTL not independently re-derived. Gross-scale cycle counts (1,376,255 per iteration) rest on this toy calibration only, extrapolated: that is a stated limit, not a verified result.

## D. Published qLDPC decoders (only what I read; numbers are as the papers/search snippets state, different noise models and circuits, NOT same-basis)
| Decoder (paper) | What I could verify | Source |
|---|---|---|
| BP-OSD (Panteleev-Kalachev; Roffe) | default baseline for six years | arXiv 2512.07057 |
| Relay-BP (Muller et al.) | abstract: outperforms BP+OSD+CS-10 on BB codes; I did not read its numbers | arXiv 2506.01779 |
| Relay-BP FPGA prototype (IBM) | BP iteration time 24 ns on gross code; same accuracy as float | arXiv 2510.21600 |
| Beam search | [[144,12,12]], p=1e-3: 17x lower LER than BP-OSD (beam width 64) | arXiv 2512.07057 |
| GARI-NMS ensemble (Savin, Maan et al.) | gross code p=1e-3: (6.70 +- 1.93)e-9 per round; ~20x better than BP-OSD; FPGA 273 ns per round average | arXiv 2510.14060 |
| GARI multi-core FPGA (Bascones et al.) | 3 cores on VCU19P, 596 ns per round | arXiv 2605.01035 |
| PriorTilt | p=1e-3 gross: 4.3x lower LER than Relay-BP, 3.1x vs beam search | arXiv 2611.13373 |
| BP-SF (fully parallel BP) | comparable to BP-OSD at low p on [[144,12,12]] | arXiv 2507.00254 |
| FEED | 1.4x to >10x lower than best of BP-OSD, Relay-BP, Tesseract on [[144,12,12]], [[288,12,18]] | INSPIRE 3246917 |
| Diversity decoding (hardware emulation) | LER >= BP+OSD on [[144,12,12]] | arXiv 2504.01164 |
No absolute LER-vs-p curves were extracted for these, so no plot or claim of ranking against them is made. The repo's own data (paper-ler-reproduction-expanded) reaches p=0.001-0.004 with 0 failures in 272-512 shots: it cannot resolve rates near 1e-9 to 1e-5, so a direct curve comparison is not statistically possible with current shots.

## E. "MM" and "PR"
MM denotes failures per million shots; it is a unit only and does not imply a million-shot run. PR denotes the physical error rate p. All comparisons are expressed on this common basis (see `results/published-decoder-comparison`).
