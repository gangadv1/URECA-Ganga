# Vivado out-of-context synthesis (and optional implementation) of the Relay-BP engine.
# Run from the vivado_ooc/ folder:
#   vivado -mode batch -source synth_ooc.tcl -tclargs <top> <part> <clk_ns> <impl:0|1>
# Example:
#   vivado -mode batch -source synth_ooc.tcl -tclargs relay_bp_single_engine_memory_p4_pipe xcvu19p-fsva3824-2-e 4.0 0
# <top> is relay_bp_single_engine_memory_p4_pipe (one engine) or relay_bp_parallel_n2_p4_pipe (N=2).
# <part> MUST be your professor's target FPGA part; the default below is a placeholder, confirm it.
set top   [lindex $argv 0]
set part  [lindex $argv 1]
set clkns [lindex $argv 2]
set impl  [lindex $argv 3]
if {$top   eq ""} {set top relay_bp_single_engine_memory_p4_pipe}
if {$part  eq ""} {set part xcvu19p-fsva3824-2-e}
if {$clkns eq ""} {set clkns 4.0}
if {$impl  eq ""} {set impl 0}

set rtl ../../../fpga/rtl
# Pipelined design only (the original non-pipelined controllers are not needed for these tops).
set files {
  relay_bp_sat18.sv relay_bp_bias18.sv relay_bp_round_div16.sv
  relay_bp_packed_sync_ram.sv relay_bp_four_bank_ram.sv relay_bp_response_memory.sv
  relay_bp_memory_fabric_p4.sv
  relay_bp_check_controller_p4_pipe.sv relay_bp_variable_controller_p4_pipe.sv
  relay_bp_convergence_controller_p4_pipe.sv relay_bp_relay_init_controller_p4.sv
  relay_bp_single_engine_memory_p4_pipe.sv
  relay_bp_gamma_rng.sv relay_bp_first_success_arbiter_n2.sv relay_bp_parallel_n2_p4_pipe.sv
}
foreach f $files { read_verilog -sv $rtl/$f }

# Gross [[144,12,12]] size. Do NOT define RELAY_BP_SIM_ASSERT (simulation-only assertions).
set generics {C=1728 V=67752 E=391320 L=2}

set out ../vivado_out/${top}_[string map {. p} $clkns]ns
file mkdir $out

synth_design -top $top -part $part -mode out_of_context -flatten_hierarchy rebuilt -generic $generics
create_clock -period $clkns -name clk [get_ports clk]

report_utilization              -file $out/utilization_synth.rpt
report_utilization -hierarchical -file $out/utilization_synth_hier.rpt
report_timing_summary           -file $out/timing_synth.rpt
write_checkpoint -force $out/synth.dcp

if {$impl} {
  # Optional: out-of-context place and route for a realistic Fmax.
  opt_design
  place_design
  route_design
  report_utilization    -file $out/utilization_impl.rpt
  report_timing_summary -file $out/timing_impl.rpt
  report_power          -file $out/power_impl.rpt
  write_checkpoint -force $out/impl.dcp
}
puts "DONE: reports in $out"
