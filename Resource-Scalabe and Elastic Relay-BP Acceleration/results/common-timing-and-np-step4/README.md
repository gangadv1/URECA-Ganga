# Step 4: work-normalised timing comparison and N x P choice

Inputs: 128 frozen STIM shots at p=0.003 (4 seeds x 32), 4 trajectories each, from
`results/canonical-n1-n2-n4-joint-sweep/canonical_trajectories.csv`; phase cycle numbers from step 1; GARI-style cycles from step 2.
Evidence classes: iterations/convergence/logical correctness = MEASURED-SOFTWARE; cycles = MODELED
(iterations x per-iteration cycles + legs x relay-init cycles, same formula as the archived joint sweep; the N=2,P=4,BA2 row
reproduces the archived 400,249,878 mean / 1,236,224,243 p95 / 1,875,628,598 p99); lane counts and the 878 BRAM36-per-engine
figure = ANALYTICAL; GARI 2.28 iterations = PAPER-REPORTED (p=0.001); 3.352 = software reproduction (p=0.002).
No FPGA number is used or implied.

## N x P (BA2, modeled mean cycles per decode)
| N \ P | 2 | 4 | 8 |
|---|---|---|---|
| 1 | 948.5M | 617.1M | 430.1M |
| 2 | 615.2M | 400.2M | 278.9M |
| 4 | 490.4M | 319.0M | 222.3M |
Convergence and logical correctness: N=1 125/128, N=2 and N=4 128/128 (no syndrome-valid logical errors at any N).
N effect is the same at every P in this model: N=2 saves 35.1% of mean cycles (paired bootstrap 95% CI of the saving is positive at every P),
N=4 saves 48.3% vs N=1 and a further 20.3% vs N=2 (CI positive). P effect: P=2->4 saves 34.9%, P=4->8 saves 30.3%.
Because cycles = iterations x per-iteration cost, N and P act independently here (N cuts iterations, P cuts cost per iteration).
Caveat: only 128 shots; p99 rests on 1-2 shots. Bank conflicts are inside the per-iteration cost.

## Marginal gains (`marginal_gains_ba2.csv`) - diminishing returns per added lane
N1P2->N2P2: 166.7M per lane; N2P2->N2P4: 53.7M; N2P4->N2P8: 15.2M; N2P4->N4P4: 10.2M; N2P8->N4P8: 3.5M.

## Pareto candidates (`pareto_candidates_ba2.csv`)
On (total lanes N*P, mean cycles): N1P2, N2P2, N2P4, N2P8, N4P8. N=1 at P>=4 and N=4 at P<8 are dominated.
Knee: N=2, P=4 (each step beyond it costs more lanes for much smaller gain). Caveat: the lane axis ignores memory.
Per-engine memory (analytical, ideal capacity) is about 878 BRAM36, so N=4 roughly doubles memory versus N=2 for the 20.3% extra saving.
The RTL fabric is hard-wired to P=4, so P=8 exists only in the model.

## Work-normalised throughput (`work_normalised_throughput.csv`)
Edge updates per cycle: Relay-BP flooding BA2 0.079 / 0.122 / 0.174 at P=2/4/8 (391,320 edges);
GARI-style layered D_XZ greedy 1.68 / 2.73 / 4.53 (D_X/D_Z block only, 57,744 edges, modeled); GARI paper rule on the WHOLE expanded graph 111.2 (193,248 edges / 1,738 cycles, U/V unit assumed to overlap as the paper states).
CORRECTION (added after first version): the first version divided by the D_X/D_Z block only (57,744 edges). The whole expanded graph has 193,248 edges, so GARI's graph is 2.0x smaller than Relay-BP's, not 6.8x.

## Decode-level decomposition (`decomposition.json`) - NOT a verdict
Relay-BP N=1,P=4,BA2 needs 617M modeled cycles per decode versus about 5.8k for the GARI-style unit at 3.35 iterations: ratio ~106,000.
Factors: iterations 190.9 vs 3.35 (57x; p=0.003 vs 0.002, 128 vs 917,504 shots, different algorithms); cycles per iteration 3.21M vs 1,728
(1,860x), of which graph size is 2.0x (391k vs 193k edges, corrected) and the rest, about 919x, is architecture (P=4 vs ~35-wide, multi-pass schedule, serial per-fault controller).
Latency in cycles is not latency in time (clock unknown for Relay-BP), and GARI's U/V unit is excluded.
What is missing for a fair comparison: GARI run on the same STIM samples (adapter is marked NOT_READY), and Relay-BP iteration counts at GARI's p.
