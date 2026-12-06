# Step 24: request-pipelined variable controller (idea 4)

Goal: remove the fixed serial cost of `relay_bp_variable_controller_p4` (14 fixed cycles per fault: five fetches of 2 cycles each plus 4 compute/write cycles)
without changing any result. New files only; the original controller is untouched.

## What changed (schedule only; arithmetic, accumulation order and memory writes are identical)
- Requests are issued back to back; the fabric answers exactly one cycle later, in order, so the controller no longer waits per request.
- row_start of fault v+1 is row_end of fault v: one pointer read per fault (plus one at the start of a pass).
- MU_SELECT / NU_SELECT states removed (the bank selection was already combinational); bank-conflict subsets go out on consecutive cycles.
- The next chunk's permutation read overlaps the current chunk's mu gather; the fault finishes in the cycle its last nu write is accepted.
Assumptions: every fault has degree >= 1 and <= 12; one fault at a time (no overlap between faults yet).

## Evidence
RTL-SIMULATED (unit level, Verilator 5.49, toy graph of 20 faults / 76 edges, 4 golden cases, stalling memory):
| memory stall period | original cycles | pipelined cycles | result |
|---|---|---|---|
| none | 564 | 271 (-52%) | 624/624 comparisons identical, 0 failures |
| 7 (testbench default) | 609 | 308 (-49%) | identical |
| 2 / 3 / 5 | 631 / 744 / 632 | 499 / 375 / 327 | identical |
Conflict/retry counters match the original (15 / 15 / 30). A deliberately broken copy (nu sign flipped) fails immediately, so the testbench does detect errors.
Model check: the formula predicts 564 for the original (exact match); the within-fault overlap schedule predicts 269 for the pipelined one vs 271 measured
(the 2 extra cycles are the one-time first-pointer fetch, not modeled).

MODELED (full Gross decoding graph, `run_pipelined_model.py`, `run_iteration_bound.py`; the model reproduces the existing 14v+8q+5r+1 formula exactly for both layouts):
| layout | variable phase, original | W=1 (this RTL) | W=2 (prefetch next fault) | whole iteration, original -> W=1 / W=2 |
|---|---|---|---|---|
| BA2 | 1,958,833 | 920,881 (-53.0%) | 785,379 (-59.9%) | 3,214,635 -> 2,176,683 (-32.3%) / 2,041,181 (-36.5%) |
| modulo | 2,489,173 | 1,133,017 (-54.5%) | 997,515 (-59.9%) | 3,788,781 -> 2,432,625 (-35.8%) / 2,297,123 (-39.4%) |
With one request channel no controller can beat the number of requests: variable-phase floor 785,376 cycles (BA2). Pipelining check and convergence the same way
would give a whole-iteration floor of 1,336,072 cycles (-58.4%, 2.41x), taking check/convergence request counts from the existing profile.

## Not shown
- No synthesis: Fmax, LUT and BRAM effects unknown. The new controller has a deeper combinational path (priority mux from cached edge addresses to request addresses) and a few extra registers.
- Verified as a stand-alone controller, not yet inside `relay_bp_single_engine_memory_p4` or the N=2 top; the ports are identical so it is a drop-in, but the engine-level testbenches have not been rerun.
- The W=2 version (prefetch the next fault during compute/write-back) is modeled only; it is not implemented.
- This does not close the gap to GARI. A ~1.5x faster iteration (up to ~2.4x if check and convergence are also pipelined) leaves the design far slower in absolute terms.
Run: `sh run_pipe_verification.sh` from the repo root (needs iverilog), or the Verilator flags in the script comment.
