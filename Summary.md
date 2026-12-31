# URECA Research Handoff — FPGA Relay-BP, Folding Heuristics, and GARI Comparison

> **Purpose:** Give a new research assistant (a collaborator or an assistant) enough context to understand the project, inspect the repository, and continue the work without treating unverified claims as established results.
>
> **Status:** Working research brief, November 2026. Numerical observations below are from earlier experiments/reports and **must be verified against the repository, scripts, configurations, and raw archived outputs** before citation or publication. This is not a claim that the final architecture or heuristics have been proved superior.

## 1. Project identity and research objective

This is an NTU URECA undergraduate research project in **quantum error correction (QEC), quantum low-density parity-check (QLDPC) decoding, and FPGA hardware acceleration**. The core decoder is **Relay Belief Propagation (Relay-BP)**, a multi-trajectory/relay-style BP decoder. The research explores how to implement it with constrained FPGA resources while reducing **high-percentile/tail decoding latency** and preserving or improving **logical error performance**.

The central hardware contribution being developed is a **resource-scalable, elastic, folded Relay-BP architecture**, especially its **folding/scheduling heuristics**. The goal is not merely to run BP on an FPGA, but to establish which architectural choices make the decoder efficient across code sizes, graph structures, and hardware budgets.

**Working research questions:**

1. How should the Tanner/decoding graph and its edges be mapped to a finite number **P of processing elements (PEs)** and memory banks to minimize stalls, conflicts, routing, and total decoding cycles?
2. Can **new folding/banking/partitioning heuristics** outperform baseline BP scheduling/folding strategies in utilization, latency, critical path, memory, and achievable frequency?
3. How many independent Relay-BP trajectories/engines **N** should run concurrently to improve difficult-case tail latency without unacceptable FPGA area or logical-error-rate costs?
4. Can the architecture accommodate **different bivariate bicycle (BBC) / QLDPC codes**, sizes, syndrome lengths, and Tanner-graph structures through a configurable testbench and data/memory layout rather than a one-off fixed graph?
5. How does the proposed **folding and datapath** compare against **GARI**, on an appropriately matched hardware/architectural basis? **Do not claim a general GARI-versus-Relay-BP winner based on unmatched software runtimes.**
6. Can the algorithmic and architectural model be translated into a software cycle model, then HLS/RTL microarchitecture, then a measured FPGA implementation with credible timing, frequency, resource, and error-rate evidence?

**Desired research contribution:** a reproducible heuristic/architecture that demonstrates measurable improvements over meaningful folding baselines and, where fair, GARI-style data paths. A result that fails to improve one metric must be reported as a trade-off, not hidden.

## 2. QEC and decoding essentials

A quantum error-correcting code encodes a smaller number of **logical qubits** into a larger number of **physical qubits**. Repeated stabilizer measurements yield a **syndrome** identifying parity-check violations without directly revealing the logical state. Physical noise and faulty measurements produce detector events. A decoder uses the syndrome and a noise model to infer a correction or error explanation.

A **QLDPC** code has sparse parity-check structure. Its decoder operates on a bipartite **Tanner/factor graph**: check/detector nodes, variable/fault nodes, and edges (incidences) connecting them. BP iteratively exchanges messages along edges. Relay-BP extends the process using relay trajectories and control/parameter scheduling to improve convergence and mitigate difficult syndromes.

A correction can satisfy the observed syndrome yet still implement an incorrect **logical operator**. Therefore, **syndrome convergence, physical error rate, and logical error rate are not interchangeable**. Count and report each explicitly. When comparing papers, establish whether they measure per-round logical error, per-shot logical failure, block error, word error, syndrome validity, or something else.

### Important terminology

- **Physical error probability `p`:** probability/parameter of physical noise in the specified model; it is an **input to the experiment**, not the decoder's logical failure rate.
- **Logical error rate (LER):** fraction of trials with incorrect logical outcome under a specified circuit/code/noise model and decoder. Specify denominator and exact failure definition.
- **Syndrome success:** correction satisfies the syndrome checks. Necessary but not sufficient for logical success.
- **Iterations:** BP message-passing rounds used before success or termination; max-iteration cap must be explicit.
- **Cycles:** modeled/RTL clock cycles, including memory conflicts, stalls, synchronization, control, and selection where appropriate.
- **Latency:** cycles divided by achieved clock frequency (plus host/I/O overhead if included). Never conflate software milliseconds, algorithmic iterations, modeled cycles, and synthesized hardware latency.

## 3. Baseline workload and historical implementation details

The main historical workload is a **Gross [[144,12,12]]-type QLDPC code**, with **12 syndrome rounds** and a circuit-level noise parameter around **`p=0.003`**. STIM/DEM-based datasets have been used.

Historical Tier-2 circuit-level graph dimensions:

| Quantity | Historical value |
|---|---:|
| Check/detector nodes `C` | 1,728 |
| Fault/variable nodes `V` | 67,752 |
| Incidences/edges `E` | 391,320 |

The project has included canonical software Relay-BP validation, fixed-point studies, graph partitioning, bank-aware layouts, N-lane modeling, a memory-backed RTL datapath, and comparison work against GARI. These are **existing experimental tracks**, not proof that every track is finalized or meets publication-level evaluation requirements.

Historical fixed-point / microarchitectural baseline:

- Signed **18-bit** messages; signed **22-bit** accumulation.
- Relay iteration cap **`M=16`** in the previously frozen configuration. **Check the exact meaning of `M` in each implementation**; do not equate it automatically with the total maximum iterations across all relay stages.
- Baseline folding **`P=4`** PEs/parallel processing lanes.
- **Full `mu` message buffering**, **marginal-only relay handoff**, reset `nu`/edge messages from physical priors at relay boundaries, and syndrome check `H e = s` as a convergence condition in the historical RTL specification.
- Baseline **N=1** memory-backed engine; **N=2** design with independent trajectories, first-success arbitration, and phase-safe cancellation.
- Historical implementation included bit-exact primitive verification, memory-backed N=1, and structural N=2 work; do **not** infer post-place-and-route frequency or resource utilization from functional simulation alone.

The exact algorithmic conventions, gamma schedules, seeds, priors, quantization/saturation, and convergence checks must be read from the canonical source and tests. The software baseline was historically cross-checked against the public Relay-BP implementation `trmue/relay`.

## 4. What “folding” means here — core architectural problem

The full Tanner graph has many more edges/updates than the FPGA can execute in one cycle. **Folding** maps those logical operations onto a limited physical set of **P processing elements**, reusing PEs across cycles. The mapping also determines which memory banks supply the necessary edge/check/variable messages, which updates can run concurrently, and when stalls or inter-bank communication are required.

This is a hardware scheduling and data-movement problem, **not merely a graph-theory partitioning problem**.

An effective folding architecture must specify:

1. **Operation graph and update dependencies:** variable-to-check and check-to-variable stages, read/modify/write hazards, convergence checks, and relay control.
2. **Mapping:** each check/variable/edge update to PE, bank, time slot, and memory address; how assignments are reused across rounds.
3. **Memory:** bank count, port limits, read/write scheduling, buffering, permutation/indirection storage, and routing/shift network.
4. **Conflict resolution:** simultaneous accesses, bank collisions, serialization, arbitration, and stalls.
5. **PE activity:** number of useful operations per cycle and fraction of PEs actually occupied.
6. **Critical path:** combinational datapath plus control/routing/memory muxes, affecting max frequency.
7. **Scalability:** parameter changes for code size, graph degree, `N`, `P`, bank count, quantization, and iteration caps.

### Why P matters

- Smaller **P**: lower area and memory-port pressure, more cycles, potentially higher utilization per PE.
- Larger **P**: more theoretical parallelism, but may hit bank conflicts, irregular graph degree, routing congestion, and poor utilization; higher P does **not** guarantee lower real latency.
- The objective is to find the **Pareto frontier**, not simply maximize P.

### Why N matters

- **N** is the number of independent Relay-BP trajectories/engines, typically with distinct gamma schedules or RNG seeds.
- First-to-converge/first-valid arbitration can reduce tail iterations; extra engines increase PE count, graph-memory footprint, control complexity, and energy.
- A trajectory can produce a syndrome-valid but logically wrong correction; selection policy and LER must be evaluated.
- N and P should be optimized **jointly** under a fixed FPGA budget, not as unrelated knobs.

### Prior indicative results (verify exact experimental definition)

- An earlier comparison favored **P=4** as a practical balance; **P=8** could be faster in some modeled settings but had worse PE utilization.
- An early N=2 software study reported **p99 iteration reduction from ~705.92 to ~407.54 (about 42.3%)**, with 640/640 logical successes in that particular dataset. A different report described about **70% p99 reduction** for a particular N=2 setup. **These are different reported experiments; do not combine or quote as one result without reconciling seeds, dataset, decoder configuration, and metric definitions.**
- In one earlier N=4 experiment, p99 improved further but there was **one syndrome-valid logical failure in 640 samples**. This is a reminder that faster convergence does not automatically preserve LER.

## 5. Main contribution: folding heuristics

**The principal open contribution is a heuristic for folding, bank assignment, scheduling, and possibly graph partitioning that is demonstrably better than suitable baselines.** The heuristic is not finalized; first establish and freeze the exact architecture and cost model so that improvements can be attributed correctly.

Candidate heuristic families to investigate, implement, and compare:

- **Naive/index/modulo mapping** as a transparent baseline.
- **Greedy load balancing** by edge count, node degree, or estimated update cost.
- **Conflict-aware banking:** minimize accesses competing for the same bank/port in a cycle.
- **Graph partitioning / METIS:** reduce cross-partition edges and routing, while explicitly measuring whether bank conflicts worsen.
- **Minimum-cut / min-cut-inspired placement:** minimize inter-PE/inter-bank communication subject to PE balance, port constraints, and timing dependencies. A smaller graph cut is **not** itself proof of fewer cycles.
- **Bank-aware folding / BA2:** place and order updates to reduce retry subsets, access collisions, and inactive lanes.
- **Joint scheduling:** choose placement, within-bank ordering, and update batching together rather than treating partitioning and folding independently.
- **Elastic/adaptive folding:** adjust active PEs or lane allocations to workload difficulty, graph properties, or memory/area budget, if feasible without excessive reconfiguration cost.
- **QC/circulant-aware storage:** exploit structured parity-check matrices to compress graph representation and reduce address-generation/memory cost, potentially freeing BRAM/URAM for N lanes.

### Prior experiments worth building on

- Historical METIS experiment: **edge cut ~10.45% versus ~74.95% for random placement**, yet **P=4 modeled cycles slightly worsened**. The reported bottleneck was **modulo-4 bank conflicts**, not graph locality alone. This is a key negative result: **do not optimize only edge cut**.
- Historical **BA2** result: roughly **57.6% fewer retry subsets**, **~9.98% fewer structural modeled cycles**, **~15% fewer trajectory-weighted cycles**, and active PE lanes **2.41 → 2.67**. These are model-specific figures; revalidate on matched workloads and alternative code families.
- Historical **M4 memory sharing** estimate: N=2 storage **7.71 → 3.93 MiB (~49%)**. An estimate is not synthesized BRAM usage. A prior ~980 BRAM36 estimate was analytical, not a place-and-route measurement.

### Minimum-cut formulation to explore

Define a graph or hypergraph whose vertices represent operations/checks/variables or memory-access groups and whose weighted edges represent data transfers, update dependencies, or shared-message access. Partition onto P PEs/banks with constraints on:

- maximum work per PE;
- memory-bank read/write port capacity per cycle;
- legal dependency/order constraints;
- BRAM/URAM footprint and routing budget;
- allowed permutation or crossbar complexity.

Possible **objective** (to be formulated and validated, not asserted as a solved result):

`min weighted_cross_partition_traffic + λ1*bank_conflict_penalty + λ2*load_imbalance + λ3*schedule_length + λ4*routing_cost`

A formal min-cut optimum may solve only a simplified subproblem; full scheduling with resource constraints can be harder. Establish what can actually be proved: e.g., a lower bound on unavoidable cut traffic for a fixed partition model, a legal conflict-free schedule, or an empirical Pareto improvement. **Do not claim “mathematically better than GARI” unless the comparator has the same assumptions and the proof is valid.**

## 6. GARI comparison — scope and fairness

**GARI is an important comparator, but the requested primary comparison is specifically about FOLDING, MEMORY ACCESS, DATA PATHS, and hardware mapping.** A broad claim that one decoder is faster or has better LER than the other is not justified unless algorithms, workloads, stopping rules, and hardware targets are controlled.

Questions to answer from the actual **GARI paper, supplementary material, and implementation**:

1. What are its **update equations, processing schedule, graph storage, memory organization, data path, and level of parallelism**?
2. Does it use explicit folding, a fixed number of PEs, time multiplexing, a systolic/streaming approach, or another mapping? **Do not assume it uses the same definition of folding.**
3. How are messages/edges/checks indexed and fetched? What is its **locality/LOC** scheme, if that acronym occurs in the source? **Resolve the acronym from the paper/code before using it.**
4. How does it avoid or resolve memory conflicts, and how many bank accesses/ports are required?
5. What is the **critical path**, number of operations per update, storage width, routing fan-out, and clock-frequency limit?
6. How do the authors define **latency**, **iterations**, **throughput**, **area**, **LER**, and **noise model**?
7. What parameters, codes, code distances, physical error rates, syndrome rounds, and maximum iteration caps do they evaluate?
8. Can we implement a **GARI-like folding/datapath baseline** in the same software cycle model or RTL microbenchmark to compare under a fixed P/area/memory budget?

### Existing software comparison (not a hardware conclusion)

One historical matched STIM-based comparison on **128 shots** reported:

- GARI: **128/128 native convergence**.
- Relay-BP N=1: **125/128**.
- Relay-BP N=2: **128/128**.
- Reported GARI software median around **4.07 ms**, versus a Relay-BP **decoder-only software median around 1,306 ms** in that implementation. These timings **must not be treated as comparable FPGA hardware latency** because the software implementations, measured boundaries, and execution paths differ.
- A historical **GARI×24** comparison was flagged as configuration-mismatched and should **not** be used as validated evidence.
- Earlier Relay-BP software profiling indicated substantial time in gamma preparation and check-node updates. Software hot spots suggest where to investigate, but do not directly identify the synthesized RTL critical path.

**Immediate task:** Read the actual GARI paper(s), identify the exact GARI variant/version and its LOC/data-path definitions, and build a side-by-side **folding/datapath specification** with explicit citations. Do not invent paper details from the project name.

## 7. BBC codes, code flexibility, and testbench design

The supervisor wants a **flexible BBC-code testbench** rather than a hard-coded demonstration for a single [[144,12,12]] graph.

A configurable workload/testbench should accept:

- BBC/QLDPC code parameters and parity-check matrices (`Hx`, `Hz`, or appropriate detector error model), including structured QC/circulant representation where applicable.
- Code size, number of logical qubits, distance (when known), number of syndrome rounds, detector count, variable/fault count, incidence count, degree distribution.
- Circuit/noise model, `p` sweep, random seeds, and number of Monte Carlo shots.
- Decoder configuration: gamma schedules, number of trajectories `N`, PEs `P`, maximum iterations, quantization, convergence and selection policy.
- Memory and folding configuration: bank count, ports, placement heuristic, schedule, buffer size, clock assumptions.

Testbench assertions should cover **correct graph dimensions, legal memory accesses, no illegal read/write hazards, syndrome satisfaction, logical correctness, software-vs-RTL agreement, cycle accounting, and parameter changes across codes**. A software testbench is necessary but not equivalent to synthesizable parameterized RTL.

**Open issue:** The exact additional BBC-code families/parameters the supervisor wants have not been established in this brief. Find them in meeting notes/papers or request them; do not invent them.

## 8. Two separate evaluation tracks — do not mix their metrics

### Track A: Decoder / QEC quality

The purpose is to determine whether the decoder solves the same quantum error-correction task correctly and efficiently.

| Metric | How to measure / caution |
|---|---|
| Physical error probability `p` | Controlled input; sweep across a defined noise model. |
| Logical error rate (LER) | Logical failures / total shots; include confidence intervals and exact failure criterion. |
| Syndrome convergence | Fraction with `H e = s`; report separately from LER. |
| Maximum iterations | Explicit cap per trajectory/relay and total budget; ensure comparators use fair limits. |
| Mean/median/p95/p99 iterations | Distribution, not just average; account for censored/failed shots. |
| Success-vs-iteration curve | Fraction solved by each iteration cap. |
| Decoder selection correctness | First-success vs other arbitration; analyze syndrome-valid logical failures. |
| Scalability across BBC codes | Same evaluation across code families/sizes/degrees and syndrome rounds. |
| Statistical quality | Enough Monte Carlo shots to resolve low LER; confidence intervals; matched seeds where appropriate. |

**Critical distinction:** Reducing iterations/latency may change LER if stopping criteria, gamma schedules, quantization, candidate selection, or maximum iteration caps change. If the proposed folding schedule is only a **semantics-preserving hardware mapping**, show that it yields the **same decoded decisions** as the reference under controlled arithmetic/order; otherwise quantify the algorithmic difference.

### Track B: Folding / FPGA architecture quality

The purpose is to show whether the architecture uses hardware effectively, independent of decoder accuracy.

| Metric | How to measure / caution |
|---|---|
| Total scheduled cycles | Per iteration, per trajectory, and per decoded shot. |
| PE utilization | Useful active PE slots / available PE slots; also per-stage and time series. |
| PE occupancy | Active PEs per cycle, average and distribution. |
| Useful updates/cycle | Completed check/variable/edge operations per clock. |
| Memory conflicts/stalls | Bank collision counts, retry subsets, wait cycles, port oversubscription. |
| Memory traffic | Reads/writes per update and per shot; inter-bank/cross-partition traffic. |
| Graph cut and locality | Cut size, normalized cut, cross-bank traffic; correlate with actual cycles. |
| BRAM/URAM/LUT/FF/DSP | **Synthesis reports**, not just spreadsheet estimates. |
| Critical path / Fmax | Timing report after synthesis and preferably placement/routing. |
| Hardware latency | `cycles / Fmax`, with a clearly defined inclusion boundary. |
| Throughput | Decoded shots/s at sustainable input rate. |
| Area-normalized efficiency | Throughput/BRAM, throughput/LUT, or throughput/area; disclose trade-offs. |
| Power/energy | Optional if tools/data available; avoid claims without measurements. |
| Scaling with N and P | N×P Pareto sweep under equal FPGA constraints. |

**Must report BOTH**: (a) fewer cycles at a given clock and (b) whether the design's Fmax drops due to extra multiplexing/routing. A schedule with fewer cycles can be slower in real time if its critical path worsens.

## 9. Comparison matrix and experimental controls

Compare **folding heuristics** under the **same Relay-BP algorithm and fixed-point rules** first, to isolate the hardware contribution. Separately compare **GARI-like datapaths/folding** on common operations or a matched FPGA target. Full end-to-end decoder comparisons can be a third, carefully qualified study.

Suggested matrix:

| Experiment | What varies | What stays fixed | Primary result |
|---|---|---|---|
| Folding baseline | Naive vs load-balanced vs METIS vs BA2 vs new heuristic | Same graph, P, N, precision, BP semantics | Cycles, PE utilization, conflicts, Fmax |
| P sweep | P=1,2,4,8,... where feasible | Same code/noise/algorithm, mapping method | Cycles/area/utilization/real latency |
| N sweep | N=1,2,4,... where feasible | Same code/noise, per-engine P and documented area budget | LER, tail latency, storage/area |
| Joint N×P | Both N and P | Total FPGA resource constraint | Pareto frontier, best feasible N,P |
| Code generalization | Different BBC/QLDPC codes | Reproducible configuration and methodology | Robustness, scheduling quality |
| p sweep | Physical noise probability | Code/rounds, fixed decoder rules | LER and iteration/latency distributions |
| Max-iteration sweep | Iteration budget | Code/noise/seeds | LER vs latency trade-off |
| GARI datapath comparison | Folding, memory, dataflow design | Common technology assumptions and equivalent update tasks | Critical path, utilization, throughput/area |

For every run, save **configuration, seed, git commit, code/DEM checksum, tool versions, quantization, stopping rule, input archive reference, and result schema**. When using different paper metrics, normalize definitions or present them separately; do not manufacture apples-to-apples numbers.

## 10. Software → cycle model → micro-RTL → FPGA plan

The user needs to understand each stage, not merely receive generated code.

### Stage 1 — Freeze the architecture specification

Document a single iteration as a dependency graph: input messages, check-node update, variable-node update, relay/gamma handling, syndrome test, termination, memory reads/writes, and PE/bank scheduling. Specify exact arithmetic widths, quantization/saturation, ports, buffering, P, N, and what constitutes one cycle. Identify the architecture's candidate critical combinational paths.

**Deliverable:** precise block diagram, operation-level schedule, memory map, and cycle-accounting rules. This must come **before** asserting a heuristic's optimality.

### Stage 2 — Build a faithful software functional reference

Implement or reuse a canonical Relay-BP reference with deterministic seeds, STIM/DEM inputs, and explicit iteration limits. Validate syndrome and logical outcomes. Confirm float/fixed-point equivalence expectations and known differences. Reproduce baseline outputs from archived datasets.

**Deliverable:** reference outputs and unit/regression tests across more than one code.

### Stage 3 — Build a cycle-accurate folding simulator

For each candidate mapping, emit PE assignments, bank accesses, stalls, operations/cycle, stage lengths, and total cycles. Use identical update dependencies and hardware resource assumptions across heuristics. Compare predictions against RTL traces for small graphs.

**Deliverable:** heuristic comparison tables, utilization plots, bank-conflict histograms, and explicit cycle traces.

### Stage 4 — Determine the critical path and design a micro-RTL benchmark

Profile the **software operations** to identify candidate expensive kernels, but recognize that the **hardware critical path** is a combinational timing path, not simply the slowest Python function. Build a **small synthesizable RTL microbenchmark** for the likely bottleneck (e.g., check-node update, accumulation/normalization, memory-bank mux/addressing, or routing)—select based on the actual architecture. Include realistic input/output registers, bit widths, fan-out, muxing, and target FPGA memory primitives.

Run synthesis and timing for that microbenchmark to obtain **Fmax**, critical path, LUT/FF/DSP/BRAM, and latency/cycles. Test multiple P/memory structures. A microbenchmark's Fmax is **not** the whole decoder's Fmax; use it to guide full integration.

### Stage 5 — HLS and/or RTL integration

Investigate HLS feasibility for the compute kernel and memory schedule. Explicitly test pipeline initiation interval, loop dependencies, memory port constraints, banking/array partitioning, and resource duplication. If HLS fails to express the desired conflict-aware schedule, use hand-written RTL for the critical sections and retain HLS where appropriate. Compare generated RTL against the same fixed-point software golden model.

**Deliverable:** synthesizeable module(s), testbench, timing/resource reports, and a documented path toward a full N×P design.

### Stage 6 — Full system and paper-quality validation

Integrate memory fabric, PE schedule, relay control, multi-trajectory arbitration, and I/O. Run the same correctness tests, measure end-to-end cycles and post-implementation timing, then produce matched LER/latency/resource comparisons. Separate algorithmic improvements (N/gamma/selection) from folding improvements (P/placement/scheduling).

## 11. Papers and literature to locate/read

**Do not invent bibliographic titles or paper claims.** These references were discussed during the project, but the exact mapping of every arXiv ID to every algorithm needs verification:

- **Relay-BP paper and official implementation** (`trmue/relay`): exact equations, gamma scheduling, relay handoff, stopping and selection, evaluation protocol.
- **GARI paper** (a PDF was previously shared as `GARI.pdf`): identify exact version, update datapath, folding/LOC terminology, target code/noise model, iteration cap, latency/area/LER metrics, and hardware assumptions.
- **arXiv:2408.07038**: previously requested for relevance to the decoder/URECA research; verify title and actual contribution before summarizing.
- **arXiv:2509.01892**: previously discussed; verify title, methodology, and relationship to the research.
- **arXiv:2605.01035**: previously discussed; verify title, methodology, and relationship to the research.
- Additional methods mentioned: **Filtered OSD**, **clustering**, **Hyperblossom**, **MWPM**, **Astra**, and **confidence-driven hierarchical decoders**. These are context/alternative decoder tracks, **not necessarily fair folding baselines**. Only compare them on decoder quality if the tasks and metrics match.

For each paper, build a structured reading sheet: **code family and size; noise model; syndrome rounds; decoder algorithm; max iterations; number of shots; LER definition; latency boundary; software/FPGA/ASIC target; frequency; resource utilization; folding/parallelism; strengths; limitations; relevance to this project's heuristic**. Quote specific figures/tables with page references rather than relying on recollection.

## 12. Repository and data organization

Historical local repository: `URECA-Ganga`; research subtree (note spelling):

`Resource-Scalabe and Elastic Relay-BP Acceleration/`

GitHub: `https://github.com/gangadv1/URECA-Ganga`

The research tree includes source code, simulation scripts, RTL, generated graphs, and experiment results. Relevant historical experiment folders include:

- `results/bank-aware-folding-layout/`
- `results/bank-aware-folding-layout-equivalence/`
- `results/graph-partitioning-metis/`
- `results/graph-partitioning-relaybp-equivalence-full/`
- `results/circuit-level-multiseed/`
- `results/n1-vs-n2-hardware-latency/`
- `results/parameterized_bb_validation/`
- `results/parameterized_bb_validation_final/`
- `results/gari-native-reproduction/`
- `results/external_decoder_benchmark/`

**Important:** A recent Git cleanup archived the entire local `results/` directory to shared OneDrive, then removed many checkpoints, plots, logs, per-shot/per-engine CSVs, and selected JSON summaries from the Git-tracked working tree. The cleanup branch `cleanup/research-results` was pushed and reportedly merged into `main`. **The OneDrive archive path/link is not provided in this handoff; request it from the user.** Some `.npz`, `.csv`, `.json`, STIM/DEM and other assets intentionally remain in Git because scripts depend on them. Do not assume every experiment can be reproduced from GitHub alone without OneDrive.

**Specific known dependencies:**

- `results/bank-aware-folding-layout-equivalence/run_ba2_equivalence.py` reads bank-aware `.npz` arrays and bank assignment CSVs from `results/bank-aware-folding-layout/`.
- `results/graph-partitioning-relaybp-equivalence-full/run_full_equivalence.py` has referenced graph inputs in `graphs/generated/gross_circuit_level/memory_Z_r12_p0p003/`, partition assets in `results/graph-partitioning-metis/`, `results/circuit-level-multiseed/paired_samples.npz`, and `results/n1-vs-n2-hardware-latency/per_shot_results.csv`.

**Before changing the repository:** inspect `README`, source entry points, manifests, experiment scripts, config files, testbenches, and Git status. Do not bulk-delete `.npz`/`.csv`/`.json` merely because they are inside `results/`. If a needed input lives in OneDrive, document the exact restoration step and checksum.

## 13. What has been shown versus what is still missing

| Area | Existing evidence / historical state | Missing or not yet demonstrated |
|---|---|---|
| Canonical Relay-BP | Software reference and validation efforts | Reproduce exact current baseline and paper conventions |
| Fixed-point | Historical 18-bit/22-bit configuration and tests | Confirm all variants and accuracy across BBC codes |
| P=4 folding | Working modeled/memory-backed baseline | Prove best choice under matched area/frequency/code constraints |
| N=2 trajectories | Tail-latency benefit in earlier runs | Robust LER confidence and joint N×P optimization |
| METIS/min-cut | Strong edge-cut reduction but worse modeled cycles | Conflict-aware objective and justified bounds/proof |
| BA2 heuristic | Positive modeled utilization/cycle observations | Generalize to BBC codes, matched RTL, synthesis, ablation |
| QC/M4 memory sharing | Estimated memory reduction | Synthesized BRAM/URAM and timing confirmation |
| GARI comparison | Limited software-level convergence/timing comparison | Fair folding/datapath/LOC/critical-path comparison |
| Hardware | Functional memory-backed RTL components and tests | Full post-synthesis/post-route Fmax, area, end-to-end latency |
| Generality | Primarily one main code/workload | Parameterized BBC-code testbench and multi-code evaluation |
| Paper-quality LER | Some finite-shot comparisons | p sweeps, sufficient shots, confidence intervals, iteration-budget sweeps |

## 14. Immediate priority order for the next collaborator

1. **Read and map the actual repo**: identify canonical decoder, current folding implementation, PE/bank organization, N/P parameters, cycle model, RTL/testbenches, and reproducibility scripts. Do not rewrite architecture before understanding it.
2. **Read GARI and Relay-BP primary papers**: produce an evidence-cited comparison **focused on folding, memory layout, data paths, and LOC**; identify what cannot be compared fairly.
3. **Freeze a concrete folding architecture**: PE schedule, bank-port constraints, memory map, iteration semantics, and measurable cost model. Clarify which parts are currently fixed and which are heuristic variables.
4. **Design and evaluate heuristics**: naive, load balance, METIS, BA2, and a new conflict-aware/min-cut-inspired approach. Track cut, conflicts, retries, PE occupancy, modeled cycles, and real hardware implications.
5. **Create BBC-flexible tests**: multiple graph/code sizes, noise models, deterministic seeds, syndrome/logical validation, and explicit max-iteration budgets.
6. **Run N×P sweeps**: LER, convergence, p95/p99 iterations, cycles, utilization, memory footprint; separate area-matched from unconstrained comparisons.
7. **Extract critical-path candidates** and build a **small registered micro-RTL implementation**; obtain actual synthesis timing and resource results before projecting full FPGA latency.
8. **Evaluate HLS feasibility** and integrate the best compute/memory approach into the full design.
9. **Produce a publication-style comparison** with precise definitions, confidence intervals, synthesis evidence, and honest limitations.

## 15. How to assist the student effectively

The student wants to **understand every major concept** while developing the research. For each proposed experiment or code change:

- First explain the underlying QEC/algorithm/hardware idea in plain language, then the mathematical/architectural detail.
- State the **hypothesis**, what exactly changes, what stays fixed, and which result would support or falsify it.
- Show how the change impacts **LER, iterations, cycles, PE utilization, bank conflicts, Fmax, area**, distinguishing direct from indirect effects.
- Use existing code/tests as ground truth; avoid inventing file paths, benchmarks, paper equations, or synthesis measurements.
- Prefer concrete, reproducible commands and targeted code modifications over repeated exploratory steps.
- Never describe a modeled cycle reduction as measured FPGA speedup, or syndrome success as guaranteed logical success.
- Do not claim the new heuristic outperforms *every* BP decoder without matched evidence. Aim to establish the strongest **defensible, clearly scoped contribution**.

### Suggested first prompt for a new collaborator

> Read this handoff and inspect the actual repository. First identify the current Relay-BP folding architecture, N/P semantics, PE and bank schedule, and relevant software/RTL files. Then build a concise table of (1) what is implemented and validated, (2) what is only modeled, and (3) what is missing. Prioritize the folding/datapath comparison with GARI and a concrete, testable conflict-aware/min-cut heuristic. Cite actual code paths and paper sections; flag any mismatch with this handoff. Explain the concepts as we go, and do not claim improvements until measurements support them.
