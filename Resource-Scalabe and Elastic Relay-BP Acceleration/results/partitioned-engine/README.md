# Step 7: graph partitioning of one engine (K parallel parts) - MODELED, result-preserving

All cycle numbers are MODELED (archived phase formulas + stated assumptions). No RTL, no synthesis, no FPGA time.
The decoder math and phase order are unchanged, so decoding results are unchanged by construction, but this is NOT yet proven in
simulation: the ground rules require a bit-exact RTL/simulation proof before any such claim. The current RTL fabric is P=4-only
and single-partition, so K>1 needs new RTL.

## Model
K parts each own 1/K of the checks and faults, have P lanes and own banks, and run each phase concurrently (phase barriers kept).
Phase cost = max over parts of the archived formula (check 9c+5q+1, variable 14v+8q+1, convergence 8c+6q+1, relay-init 8qe+1) with
per-phase retry factors measured on the whole graph (assumption). K=1 reproduces the step-1 numbers exactly (asserted).
Cut edges (check and fault in different parts) cost one message per phase per iteration; link rate W messages/cycle/part
(W=P wide, W=1, W=0.25 narrow); communication added after local work (conservative). Not modeled: crossbar area/latency,
halo buffers, any memory duplication (assumed none), clock effects.

## Partitioners (cut fraction of the 391,320 edges)
| K | contiguous (original order) | METIS | random balanced |
|---|---|---|---|
| 4 | 0.113 | 0.112 | 0.750 |
| 8 | 0.253 | 0.226 | 0.875 |
| 16 | 0.529 | 0.342 | 0.937 |
| 32 | 0.766 | 0.451 | 0.969 |
Check and fault counts are exactly balanced in every part (METIS output post-balanced to equal counts).

## Cycle speedup per iteration vs K=1 (BA2, P=4)
| K | link | contiguous | METIS | random |
|---|---|---|---|---|
| 8 | W=P | 7.51x | 7.52x | 7.32x |
| 16 | W=P | 14.54x | 14.82x | 14.49x |
| 16 | W=0.25 | 8.05x | 9.47x | 6.59x |
| 32 | W=P | 28.32x | 29.39x | 28.68x |
| 32 | W=1 | 22.97x | 25.86x | 22.96x |
| 32 | W=0.25 | 13.09x | 17.46x | 12.77x |
Reading: speedup is close to K whenever the links are wide. A good min-cut matters only when the inter-part links are narrow AND K is 16 or more
(at K=32, W=0.25: METIS 17.5x vs 13.1x contiguous and 12.8x random). For K up to 8, simply slicing by the original (round-ordered) index is as good as METIS.
The earlier METIS-for-bank-conflicts result (no benefit) is a different use; this is min-cut as inter-part communication.

## Ladder of modeled improvements (P=4; `ladder.csv`)
| Rung | cycles / iteration | vs GARI 1,738 | N=2 mean cycles / decode |
|---|---|---|---|
| 0 original layout, 14 cyc/fault | 3,788,781 | 2,180x | 471.1M |
| 1 + BA2 | 3,214,635 | 1,850x | 400.2M |
| 2 + pipelined scalar reads (14->10, simulated RTL patch, not merged) | 2,943,627 | 1,694x | 366.7M |
| 3 + K=8 METIS parts | 393,660 | 227x | 49.0M |
| 3b + K=16 | 199,939 | 115x | 24.9M |
| 3c + K=32 | 100,917 | 58x | 12.6M |
| 4 hypothetical 5 cyc/fault at K=32 (NOT a design) | 90,332 | 52x | 11.3M |
Rung 0 and 1 N=2 means reproduce the archived 471.1M (optimal_n_study) and 400,249,878 (final_system_comparison).
Even at K=32 (128 lanes per engine) one iteration is still ~58x GARI's 1,738 cycles, so the remaining gap is the multi-pass schedule, not lane count.

## N x K x P (`nkp_grid.csv`, total lanes N*K*P, METIS, W=P)
At equal 128 total lanes: N=1,K=32,P=4 mean 21.0M vs N=4,K=8,P=4 42.4M vs N=2,K=16,P=4 27.0M. Spending lanes on K and P cuts the mean far more than on N.
N still matters for tails and robustness (N=1 failed 3/128 shots; N=2,K=32,P=2 has p99 99.9M vs 213M for N=1,K=32,P=4 at equal lanes).
Mean-latency Pareto front (W=P), lanes: 2 N1K1P2; 4 N1K2P2; 8 N1K4P2; 16 N1K8P2; 32 N1K16P2; 64 N1K32P2; 128 N1K32P4; 256 N2K32P4; 512 N2K32P8; 1024 N4K32P8.
Lanes are not area: memory per engine (analytic ~878 BRAM36 ideal) is assumed NOT to grow with K, which is optimistic and unverified.
