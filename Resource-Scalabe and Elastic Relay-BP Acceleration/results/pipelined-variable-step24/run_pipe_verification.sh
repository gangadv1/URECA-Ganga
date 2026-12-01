#!/bin/sh
# Run from the repo root (the testbench opens fpga/verification/memory_backed_variable/variable_cases.txt).
# Compares the pipelined variable controller with the original on the same golden vectors and stalling memory.
set -eu
python3 fpga/verification/memory_backed_variable/generate_variable_vectors.py
for TOP in tb_relay_bp_variable_controller_p4 tb_relay_bp_variable_controller_p4_pipe; do
 DUT=fpga/rtl/relay_bp_variable_controller_p4.sv; [ "$TOP" = tb_relay_bp_variable_controller_p4_pipe ] && DUT=fpga/rtl/relay_bp_variable_controller_p4_pipe.sv
 iverilog -g2012 -DRELAY_BP_SIM_ASSERT -s $TOP -o /tmp/$TOP.vvp \
  fpga/rtl/relay_bp_round_div16.sv fpga/rtl/relay_bp_sat18.sv fpga/rtl/relay_bp_bias18.sv \
  fpga/rtl/relay_bp_response_memory.sv $DUT fpga/testbench/$TOP.sv
 echo "== $TOP"; vvp /tmp/$TOP.vvp | grep -E "case=1 |CONTROLLER_RESULT"
done
# (Verilator was used for the numbers in the README: verilator --binary --timing -CFLAGS "-std=c++20 -fcoroutines" -DRELAY_BP_SIM_ASSERT ...)
