# Resource-Scalable and Elastic Relay-BP Acceleration for Real-Time Quantum LDPC Decoding

NTU URECA project CCDS26039. The project studies how to accelerate Relay-BP decoding of quantum LDPC codes on an FPGA, using the gross [[144,12,12]] bivariate-bicycle code under circuit-level noise (12 rounds, Z memory) as the target.

## Research question

Can a Relay-BP decoder be made fast and resource-efficient enough for real-time use by (1) storing the parity-check matrix in a compressed quasi-cyclic form and (2) running several Relay-BP trajectories in parallel, with the first one to succeed supplying the answer? The Relay-BP algorithm itself is left unchanged.

## What exists today

| Area | Status | Evidence class |
|---|---|---|
| Relay-BP software model (floating-point and fixed-point), agreement with the official implementation | Done | Measured-software |
| Layered versus flooding schedule | Layered needs fewer iterations at the same arithmetic (for example 85.0 versus 132.5 mean iterations at p=0.003, 3,500 shots) | Measured-software |
| Parallel engines (N) and lanes (P), first-success arbitration | Studied | Measured-software, modeled |
| Memory layout, folding and graph partitioning | Studied | Modeled |
| Comparison with the GARI decoder on identical shots | Done at p=0.001 to 0.005. GARI needs about 13.3 thousand cycles per decode (measured iterations times modeled cycles per iteration); the modeled layered design (N=1, W=256) is about 38 to 123 times slower, middle estimate 47 times. No claim is made that this design beats GARI. | Measured-software and modeled |
| Pipelined controllers and memory fabric | Verified on small test graphs only | RTL-simulated (Verilator) |
| Logic resources | Single estimate | Yosys estimate |
| Vivado synthesis, clock frequency, gross-scale RTL | Not done | None |

Cycles are not seconds, and no clock frequency exists.

## Where to find things

| Path | Contents |
|---|---|
| `Resource-Scalabe and Elastic Relay-BP Acceleration/` | The research workspace: code, results and documents (see below) |
| `Resource-Scalabe and Elastic Relay-BP Acceleration/results/README.md` | **Index of every study, grouped by theme, with its evidence class** |
| `Resource-Scalabe and Elastic Relay-BP Acceleration/docs/` | Literature summary, proposal, architecture notes, diagrams, meeting notes |
| `Proposal1.docx` | The research proposal (quasi-cyclic compressed storage and parallel Relay-BP lanes) |
| `architecture.md`, `relay_ensemble_sim.py` | The proposal's architecture description and the behavioural model that accompanies it |
| `master-proposal/` | Project blueprint and the technical specification with verification gates |
| `Summary.md` | Research handoff brief (November 2026) for a new collaborator; its numbers predate the later results |
| `comparison_experiments/`, `COMPARISON_SUMMARY_FOR_USER.txt` | Early Relay-BP versus GARI comparison framework; superseded by `results/standardized-comparison/` and `results/gari-*` |
| `onedrive_upload_2026-12-06/` | Snapshot of the results pack shared on 6 December 2026 |

### Inside the workspace

| Folder | Contents |
|---|---|
| `reference/` | Floating-point and fixed-point reference decoders and the GARI reference code |
| `graphs/` | Code-graph and circuit construction (Stim, detector error models) and the generated graphs |
| `relay_models/`, `simulations/`, `experiments/`, `configs/` | Model variants, simulation drivers, experiment helpers and configuration |
| `fpga/` | RTL (`rtl/`), testbenches, synthesis and implementation material |
| `verification/` | Graph-package checks and test vectors |
| `results/` | One folder per study, with data and notes |
| `datasets/`, `figures/`, `scripts/` | Shared inputs, figures and utilities |

## Reading order

1. This page.
2. `results/README.md`, then `results/final-software-model-summary/` and `results/standardized-comparison/`.
3. `docs/architecture/` for the hardware design, then `fpga/rtl/README.md`.

## Rules the results follow

- Evidence classes are kept separate and labelled: Measured-software, Modeled, RTL-simulated, Analytical, Yosys estimate, Vivado.
- No clock frequency, LUT, BRAM or power figure appears unless it was produced by a tool run.
- RTL changes are kept bit-exact with the previous outputs.
- Errors are reported as measured; "failures per million shots" is a common scaling base, not a million-shot run.

## Background chats

ChatGPT Chats

https://chatgpt.com/share/6a527905-1194-83ec-8654-7112dda90d60

https://chatgpt.com/share/6a527943-97a8-83ec-ad99-f26f872172a7

https://chatgpt.com/share/6a57cbcc-03e0-83ec-8068-d60f793dbd19

Gemini Chats

https://share.gemini.google/UnNLO6ieRnBn
