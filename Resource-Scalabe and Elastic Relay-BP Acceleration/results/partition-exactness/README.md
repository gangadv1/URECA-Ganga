# Step 8: software-level exactness check for partitioned execution

Question: does running the canonical fixed-point Relay-BP as K parallel parts (each part owning 1/K of the checks and faults, with
private edge-message memories and explicit exchange of boundary messages only) give exactly the same decoding as the reference?

Result (20 runs = 5 real p=0.003 shots x {METIS K=2, 4, 8; random K=4}; shots have 22-96 iterations, one has 2 relay legs):
**bit-exact in all 20.** In every one of the 880 iteration checks, hashes of the check-to-variable messages, variable-to-check messages and
beliefs equal the reference decoder's, and the final decision, iteration count and relay legs are identical. Zero mismatches.

What this does and does not show
- It shows the partitioned schedule needs no data other than the cut-edge messages: a part reading a message that was never delivered raises an error, and none did.
  Exactness also holds for a random (terrible) partition, so correctness does not depend on partition quality; only speed does.
- The `message_count_matches_model` column is true by construction (the executor sends one message per cut edge per phase), so it only confirms the executor and the
  step-7 model use the same communication rule; it is not independent evidence about hardware traffic.
- The ranking weight (used only to pick among several valid solutions) is reduced from the assembled decision. S=1 here, so it never changes a decision.
- This is a SOFTWARE model of the schedule, using the reference's own saturation/rounding functions. It is not RTL and not a cycle measurement. The speedups in step 7 are
  still modeled. The ground rule (bit-exact in RTL simulation before any cycle claim) is still open.
- Only 5 shots; they were chosen as low-iteration shots plus one multi-leg shot to keep the Python runtime short.
