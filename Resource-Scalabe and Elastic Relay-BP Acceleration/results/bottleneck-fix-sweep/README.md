# Fixing the memory-channel bottleneck: modeled sweep over W lanes/banks

Evidence class: MODELED cycles (`results/layered-engine-cycle-model`), iteration counts MEASURED-SOFTWARE (layered variant,
not bit-exact to IBM's Relay-BP), GARI reference analytical. Nothing is RTL or synthesized: no area, Fmax or power here.
Reproduce: `python3 results/bottleneck-fix-sweep/summarize_sweep.py` (reads the existing sweep CSVs, re-simulates nothing).

## The bottleneck and the two fixes modeled
Current flooding design: one memory channel, 1 request per cycle, three passes per iteration -> about 1.38M cycles per
iteration (floor 1.34M) and about 191 iterations per decode -> about 264M cycles per decode (N=1, P=4; estimate, not run).
Fix A (layered, check-by-check schedule): checks are read and updated one after another, with W edge lanes and W memory
banks; the per-iteration cost drops to 8k to 59k cycles. Fix B (same change): the layered schedule needs fewer iterations (about 76 vs 191).
W is both the number of lanes and the number of banks (more banks = a wider memory path).

## Results (mean modeled cycles per decode, Lat = 8, "middle" scenario: reordered checks + syndrome sweep)

Note on the GARI reference: the 231k-cycle reference used in the GARI columns below is superseded. The measured GARI reference is about 13.3k cycles per decode (7.64 mean iterations x 1,738 cycles per iteration, 640 shots at p=0.003). Against the measured reference the same cycle counts are about 340x (W=16), 189x (W=32), 110x (W=64), 69x (W=128) and 47x (W=256) for N=1, and about 270x, 150x, 87x, 55x and 37x for N=2. The table is kept as originally computed.
| W lanes/banks | Cycles per iteration | N=1 cycles | N=1 x GARI ref (231k) | N=1 speed-up vs current (264M) | N=2 cycles | N=2 x GARI ref (153k) |
|---|---|---|---|---|---|---|
| 16 | 58,989 | 4.51M | 19.5 | 59x | 3.59M | 23.4 |
| 32 | 32,769 | 2.51M | 10.9 | 105x | 1.99M | 13.0 |
| 64 | 19,087 | 1.46M | 6.3 | 181x | 1.16M | 7.6 |
| 128 | 11,986 | 0.92M | 4.0 | 288x | 0.73M | 4.8 |
| 256 | 8,121 | 0.62M | 2.7 | 425x | 0.49M | 3.2 |
Today (flooding, about 264M cycles per decode, estimate): about 20,000x the measured GARI reference of 13.3k cycles (the earlier figure of about 1,100x used the superseded 231k reference). Other scenarios are in `bottleneck_fix_sweep.csv`: optimistic (fused syndrome, incremental beliefs)
gives 2.2x the superseded reference at W=256 and conservative (natural order, recompute sweeps) gives 7.0x the superseded reference; against the measured reference these are about 38x and 123x.

## What it shows
- Splitting the gain: at W=256 the cycles per iteration fall about 170x (1.38M -> 8.1k) and iterations about 2.5x (191 -> 76.5).
  Both come from the layered schedule; the memory width is what makes the first factor large.
- Diminishing returns: each doubling of W cuts cycles by 1.8x, 1.7x, 1.6x, then 1.5x (16 -> 256 gives 7.3x for 16x the banks).
- W=256 is about one check per cycle (check degree is up to 242): it is the GARI-like point and needs 256 banks. W=64 is already
  about 181x faster than today at 6.3x the GARI reference.
- Bank conflicts matter at large W: at W=256 the check pass takes 6,307 cycles against an ideal 1,728 (3.6x), because the
  greedy bank assignment is imperfect. A better colouring heuristic (see `folding-heuristics-extended`) is a lever here; not tested.
- Adding engines (N=2) helps by about 20% at every W; the memory-channel fix is the bigger effect.

## Limits
- These are cycles, not time: no Fmax, and no area for W banks plus the crossbar. Area for this design has not been estimated.
- The layered variant's accuracy is only checked as 256/256 shots converged and correct; it is not bit-exact to IBM's Relay-BP.
- Reordered iterations (76.5, 60.8) were measured with the W=256 check order and reused for other W.
- The speed-up vs current mixes the pipelined flooding estimate (264M, not run) with modeled layered cycles.
- GARI's graph has about half as many edges per check as this graph, so the ratio to GARI is not like for like.

## Time versus area (`area_time_table.csv`, `area_time_table.py`)
Cycles are the modeled "middle" scenario, N=1. Area columns: check-tile logic from Yosys counts of the layered check-update tile
(generic Xilinx 7-series mapping, `results/layered-engine-cycle-model/rtl`, W=256 extrapolated linearly); BRAM is an ANALYTICAL
estimate from memory bits (beliefs 22 bit and prior/gamma in W banks; messages and edge-index in wide words; BRAM18 granularity).
| W | Check-tile LUT | DSP | BRAM36-equiv (analytical) | Cycles per decode | x GARI ref |
|---|---|---|---|---|---|
| 16 | 4.3k | 16 | 477 | 4.51M | 19.5 |
| 32 | 8.5k | 32 | 485 | 2.51M | 10.9 |
| 64 | 17.0k | 64 | 533 | 1.46M | 6.3 |
| 128 | 33.8k | 128 | 565 | 0.92M | 4.0 |
| 256 | about 67.6k | 256 | 757 | 0.62M | 2.7 |
| Flooding engine today (Yosys, UltraScale+) | 14.1k (whole engine) | 1 | 1,010 | about 264M (estimate) | about 1,100 |

- Memory is not the cost of the layered design: its BRAM (477 to 757) is below today's engine (1,010) because it keeps fewer arrays,
  and BRAM grows slowly with W. The cost is logic and DSPs in the check tile: DSPs equal W, and LUTs grow linearly with W.
- Doubling W roughly doubles the logic but cuts cycles by only 1.5x to 1.8x, so the best trade-off is at a moderate W (about 64 to 128).
- W=64: about 17k LUTs, 64 DSPs, about 533 BRAM for a design that is modeled 181x faster than today and 6.3x GARI's cycle count.

Limits: the area excludes the crossbar between banks (GARI reports 10 to 20 percent routing overhead), the check-order ROM, the relay
blend unit and the controller; tile counts use a different tool mapping (7-series) than the flooding engine count (UltraScale+), so
the comparison is rough; BRAM is analytical, not synthesized; no Fmax, so cycles cannot become time.
