# Step 15: modeled cycle cost of a GARI-style layered Relay-BP engine (Gross canonical graph)

Evidence classes: iterations = MEASURED-SOFTWARE (step 14 layered variant, alpha 28/32, same 128 shots x 2 engines); cycles = MODELED; BRAM = ANALYTICAL floor. Nothing is RTL or synthesized.

Model (`run_layered_cycles.py`): W edge lanes; variable beliefs in W banks assigned by greedy co-access coloring; per-check cycles = max(ceil(d/W), max bank occupancy);
read-after-write hazard between checks sharing a variable (Lat cycles after the earlier check's reads end); check order either natural or greedily reordered to avoid hazards.
Per-iteration extras: V-pass for relay blend (ceil(V/W)); optional syndrome sweep (ceil(E/W)); optional full belief recompute sweep (ceil(E/W)).
Scenarios: optimistic = reordered + fused syndrome + incremental beliefs; middle = reordered + syndrome sweep; conservative = natural order + syndrome sweep + recompute.

Reordering changes the update order, so it was re-measured in software (`run_layered_reordered.py`, order from W=256, Lat=8): 256/256 rows converged and logically correct, mean iterations 76.3 vs 68.9 (natural), max 1046 vs 478.
Valid pairings: reordered iterations with optimistic/middle; natural iterations with conservative. `results/w256_lat8_summary.csv` also contains mismatched pairings (reordered + conservative, natural + optimistic): ignore those rows.

Result at W=256, Lat=8, reordered, mean cycles per decode: N=1 505k (optimistic), 622k (middle); N=2 401k, 494k. Natural + conservative: 1.63M (N=1), 1.41M (N=2). GARI reference (same 128 shots, analytical): 231k (1 member), 153k (2). Both are superseded: the measured GARI reference is about 13.3k cycles per decode (7.64 iterations x 1,738 cycles per iteration, 640 shots at p=0.003), so the layered N=1 and N=2 results above correspond to about 47x and 37x GARI (middle scenario), not 2.7x.
Edges per check here are ~226 vs ~112 in GARI's graph, so GARI reads about half as many edges. GARI's exact lane count is not known to me.
Not covered: LUT/DSP/Fmax, bank-assignment optimality (greedy), exactness of an incremental-belief hardware version, tail for GARI.
