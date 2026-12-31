# Results index

Each folder here holds one study: its own README (where present), scripts, and the data it produced. This page groups them by theme so a reader can find the evidence behind each claim.

## How to read the evidence labels

Every result belongs to one class. Classes are not mixed in a single number.

| Label | Meaning |
|---|---|
| **Measured-software** | Decoding run in software on sampled shots (Stim circuits, Python/NumPy or the official Rust Relay-BP). Error rates, iteration counts. |
| **Modeled** | Cycle or memory-access counts computed by a model of the hardware design. The design behind the model is not built. |
| **RTL-simulated** | Verilog simulated in Verilator on small test graphs. No gross-scale RTL run exists. |
| **Analytical** | Arithmetic or counting argument with no decoding run. |
| **Yosys estimate** | Logic-resource estimate from Yosys synthesis. Not Vivado. |
| **Vivado** | None yet. Folders marked "blocked" record the missing steps. |

Cycles are not seconds. No clock frequency (Fmax) exists. All results use the gross [[144,12,12]] bivariate-bicycle code unless a folder says otherwise. "Failures per million shots" means the failure count scaled to a common base of one million shots; it does not mean one million shots were run.

## 1. Summaries and briefings (start here)

| Folder | What it contains | Evidence class |
|---|---|---|
| `final-software-model-summary/` | Final summary of the software model: algorithm settings, fixed-point format, accuracy and iteration counts | Measured-software |
| `empirical_campaign/` | Repository audit and normalized tables and plots from earlier campaigns; the final summary states what was and was not completed | Mixed, labelled per file |
| `metrics-scorecard/` | Scorecard of latency, accuracy, speed and memory across designs | Mixed, labelled per row |
| `standardized-comparison/` | Relay-BP designs and GARI on one basis: iterations, cycles per iteration, cycles per decode, error rate | Measured-software and modeled |
| `rtl-and-cycle-model-recheck/` | Verilator regression re-run, cycle-model check against toy RTL, reference list of published decoders | RTL-simulated, modeled |
| `prof_briefing_20261010/` | Briefing prepared for the 10 October 2026 meeting | Mixed, labelled per section |

## 2. Relay-BP software model and accuracy

| Folder | What it contains | Evidence class |
|---|---|---|
| `baseline-simulations/` | Small paired code-capacity baseline of canonical floating-point Relay-BP | Measured-software |
| `ablation-relay-behavior/` | Paired ablation of Relay-BP behaviours on the same shots | Measured-software |
| `circuit-level-baseline/` | Circuit-level (12 noisy rounds, p=0.003) paired baseline | Measured-software |
| `circuit-level-ablation/` | Circuit-level ablation of Relay-BP behaviours | Measured-software |
| `circuit-level-sweeps/` | First paired circuit-level parameter sweep | Measured-software |
| `circuit-level-multiseed/` | Multi-seed validation of the shortlisted configurations | Measured-software |
| `paper-ler-reproduction/`, `paper-ler-reproduction-expanded/` | Logical error rate at p=0.001 to 0.005 compared with the published Relay-BP curve | Measured-software |
| `official-crosscheck-high-p/` | Cross-check against the official Relay-BP implementation at p=0.004 and 0.005 | Measured-software |
| `stim-pipeline-validation/` | Validation of the Stim circuit and detector-error-model pipeline | Measured-software |
| `faithfulness-check/` | Check that the reference code follows the intended algorithm | Measured-software |
| `accuracy-frontier/` | Large-shot runs at higher physical error rates and their failing shots | Measured-software |
| `hard-shot-trajectory-analysis/`, `hard-shot-fixed-trajectory-analysis/` | Behaviour of floating-point and fixed-point decoding on hard shots | Measured-software |
| `stagnation-multip-validation/`, `full-dataset-stagnation-analysis/` | Stagnation behaviour across physical error rates and the full dataset | Measured-software |
| `active-set-sparsity-experiment/` | Whether exploiting syndrome sparsity reduces Relay-BP work | Measured-software |
| `external_decoder_benchmark/` | Paired benchmark of BP and BP-OSD on a runtime-limited prefix of the shared samples | Measured-software |

## 3. Layered versus flooding schedule

| Folder | What it contains | Evidence class |
|---|---|---|
| `layered-relay-bp-software-variant/` | Software implementation of the layered schedule, with two damping settings | Measured-software |
| `layered-relay-bp-heldout-check/` | Held-out check of the layered schedule | Measured-software |
| `layered-vs-flooding-p-sweep/` | Layered and flooding accuracy and iterations at p=0.002 to 0.005, including a 3,500-shot run at p=0.003 and a pooled run at p=0.004 and 0.005 | Measured-software |
| `layered-engine-cycle-model/` | Cycle model of a layered engine | Modeled |
| `bottleneck-fix-sweep/` | Cycle model of the memory-channel bottleneck and its fix across lane and bank counts | Modeled |

## 4. Parallel engines (N), lanes (P) and arbitration

| Folder | What it contains | Evidence class |
|---|---|---|
| `canonical-n1-n2-n4-joint-sweep/` | Joint decoding sweep for N=1, 2 and 4 engines | Measured-software |
| `n-scaling-canonical/`, `n-scaling-canonical-n8-complete/` | Scaling to N=1, 2, 4, 8 and 16 engines | Measured-software with a cycle model |
| `n-scaling-execution-accounting/` | Accounting of engine work in the scaling runs | Modeled |
| `flooding-wasted-trajectories/` | Fraction of engine work wasted with N flooding engines | Modeled |
| `n1-vs-n2-hardware-latency/` | Paired hardware-latency screening of N=1 versus N=2 | Modeled |
| `n2-stagnation-priority/`, `n2-stagnation-priority-multip/` | Shared-resource model of N=2 with stagnation priority, and its multi-p audit | Modeled |
| `engines-vs-lanes-grid/`, `engines-vs-lanes-timing-study/` | Grid of engines (N) by lanes (P) and work-normalised timing | Modeled |
| `parallel-trajectory-model/` | Assessment of concurrent trajectories and six selection policies | Measured-software, modeled |
| `optimal_n_study/`, `resource_tradeoff_analysis/` | Choice of N against deadline and resources | Modeled |
| `elastic-ensemble-hedging/` | Elastic (hedged) launch of engines | Modeled |

## 5. Fixed-point arithmetic

| Folder | What it contains | Evidence class |
|---|---|---|
| `fixed-point-characterization/` | Fixed-point behaviour against the floating-point reference | Measured-software |
| `format-sweep-tier1/` | Screening of fixed-point formats on the code-capacity problem | Measured-software |
| `fixed-point-multiseed-lock/` | Five-seed lock of the unscaled saturating format | Measured-software |
| `fixed-point-dynamic-range/` | Dynamic-range assessment | Analytical |
| `fixed-point-block-floating/`, `fixed-point-separated-exponents/`, `fixed-point-outlier-clipping/` | Alternative exponent schemes and their assessment | Measured-software |
| `float-fixed-multilane-reconciliation/` | Float, fixed and N=2 reconciliation | Measured-software |

## 6. Memory layout, folding and graph partitioning

| Folder | What it contains | Evidence class |
|---|---|---|
| `folding-factor-sweep/` | Folding-factor sweep | Modeled |
| `folding-heuristics-measurement/`, `folding-heuristics-extended/`, `folding-ratio-small-instances/` | Bank-assignment heuristics measured on the decoder graphs | Modeled |
| `heuristic-baselines/` | Baseline bank-assignment heuristics against BA2 | Modeled |
| `bank-aware-folding-layout/`, `bank-aware-folding-layout-equivalence/`, `bank-aware-folding-layout-refinement/` | The bank-aware (BA2) layout, its decoding equivalence and refinement | Modeled, with decoding checks |
| `bank-aware-layout-decision/` | Decision between BA2, F1 and F3 layouts | Modeled |
| `ba2-generalization/`, `ba2-stagnation-factorial/` | BA2 on other conditions and combined with stagnation handling | Measured-software |
| `folding-model-on-gari-graphs/` | Folding model applied to GARI's graphs | Modeled |
| `graph-partitioning-baseline/`, `graph-partitioning-metis/`, `graph-partitioning-folding-model/` | Graph partitioning baselines and the folding/access model | Modeled |
| `graph-partitioning-relaybp-equivalence/`, `graph-partitioning-relaybp-equivalence-full/` | Check that partitioned and reordered decoding gives the same results | Measured-software |
| `partitioned-engine/`, `partition-exactness/` | One engine split into parallel parts and the exactness check | Modeled, measured-software |

## 7. Memory subsystem and controllers (RTL work)

| Folder | What it contains | Evidence class |
|---|---|---|
| `relaybp-memory-optimization/` | Memory-optimization study | Modeled |
| `relaybp-memory-m4-cycle-model/`, `relaybp-memory-m4-validation/` | Cycle model and address-level validation of the M4 memory controller | Modeled |
| `m4-memory-fabric-rtl/` | Standalone memory-fabric RTL validation | RTL-simulated |
| `m4-memory-fabric-synthesis/` | BRAM inference study; blocked | Not completed |
| `pipelined-variable-controller/`, `pipelined-check-and-convergence-controllers/` | Pipelined controllers, bit-exact to the unpipelined versions | RTL-simulated |
| `parameterized_bb_validation/`, `parameterized_bb_validation_final/` | Parameter-driven bivariate-bicycle pipeline on the gross code and new parameter sets, at N1/P2 and N2/P4 (the second folder is the final run) | RTL-simulated |

## 8. Hardware resources

| Folder | What it contains | Evidence class |
|---|---|---|
| `hardware-resource-estimate/` | Logic-resource estimate from Yosys; `failed-attempts/` holds a synthesis run that did not finish | Yosys estimate |
| `vivado-n1-baseline/` | N=1 Vivado baseline; blocked before synthesis | Not completed |

## 9. Comparison with GARI and with published decoders

| Folder | What it contains | Evidence class |
|---|---|---|
| `gari-native-reproduction/` | Reproduction of the official GARI decoder | Measured-software |
| `gari-same-stim-adapter/` | Adapter that feeds the same Stim shots to GARI and Relay-BP | Measured-software |
| `gari-relaybp-matched-audit/` | Audit of what a matched GARI and Relay-BP comparison requires | Analytical |
| `gari-relaybp-same-basis-gates/` | Adapter gate checks and the paired result on 640 frozen shots | Measured-software |
| `gari-640-shot-run/`, `gari-comparison/` | Earlier GARI runs and comparison | Measured-software |
| `gari-multi-p-runs/` | GARI at p=0.001 to 0.005 (10,000 shots each) with same-shot comparison and per-decode consistency check | Measured-software |
| `gari-style-serial-baseline-model/` | GARI-style serial baseline in the folding cost model | Modeled |
| `published-decoder-comparison/` | Comparison with published qLDPC decoders as published, not on the same shots | Published figures |

## Conventions

- Folder names are lowercase with hyphens. A few older folders use underscores (`empirical_campaign`, `optimal_n_study`, `prof_briefing_20261010`, `resource_tradeoff_analysis`, `external_decoder_benchmark`, `parameterized_bb_validation*`); their names are kept because other notes refer to them by path.
- A folder's own README states its settings, seeds, shot counts and limits. Where a folder has no README, its manifest or report file serves the same purpose.
