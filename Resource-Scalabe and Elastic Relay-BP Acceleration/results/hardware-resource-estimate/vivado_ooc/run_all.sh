#!/bin/bash
# Usage: ./run_all.sh <part> [clk_ns]
# Runs one engine, then the N=2 top, synthesis only; then re-run with impl=1 for place and route.
PART=${1:?give the target part, e.g. xcvu19p-fsva3824-2-e}
CLK=${2:-4.0}
for TOP in relay_bp_single_engine_memory_p4_pipe relay_bp_parallel_n2_p4_pipe; do
  vivado -mode batch -source synth_ooc.tcl -tclargs $TOP $PART $CLK 0 -log ../vivado_out/${TOP}.log -journal /dev/null
done
python3 parse_vivado_util.py ../vivado_out > ../vivado_resources.csv && cat ../vivado_resources.csv
