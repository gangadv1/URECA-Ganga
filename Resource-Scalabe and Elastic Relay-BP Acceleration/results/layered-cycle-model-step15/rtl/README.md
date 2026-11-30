# Layered check-update tile (RTL sketch) and open-source synthesis counts

Files: `lay_tile.v` (W-lane tile: reduce -> merge -> apply), `gen_vectors.py` (Python reference = step 14 layered_pass, alpha 28/32), `tb.v` (iverilog testbench), `synth/stat_W*.txt` (Yosys `synth_xilinx -family xc7 -flatten` reports).
Verification: 400 random checks (degree 2..64, 1..4 chunks at W=16, saturation corners and ties): 11,113 lane outputs, 0 mismatches against the Python reference. Only the W=16 tile was simulated.
Assumptions not from the project RTL: message width 18, belief width 22, symmetric saturation, alpha as (x*28+16)>>5.
Synthesis counts are technology-mapped cell counts from Yosys (generic Xilinx 7-series mapping). No place-and-route, no timing, no Fmax, no power. The tile is unpipelined (44 flip-flops), so counts exclude pipeline registers.
Excluded: belief/message memories (BRAM), check-order ROM, syndrome logic, relay blend unit, controller.

| W lanes | LUTs | CARRY4 | DSP48E1 | FDRE |
|---|---|---|---|---|
| 16 | 4,286 | 512 | 16 | 43 |
| 32 | 8,532 | 1,024 | 32 | 44 |
| 64 | 16,990 | 2,048 | 64 | 45 |
| 128 | 33,813 | 4,096 | 128 | 46 |
| 256 | about 67.6k (extrapolated, linear) | about 8,192 | about 256 | n/a |
