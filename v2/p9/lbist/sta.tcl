# Setup at TT before placement, ideal clock: env NET, TOP, optional CASE (ports held at 0)
foreach l {lib.lib sram.lib} { read_liberty $l }
read_verilog $::env(NET); link_design $::env(TOP)
create_clock -name core_clk -period 40 [get_ports clk]; set_clock_uncertainty 0.25 [get_clocks core_clk]
set_input_delay 8 -clock core_clk [all_inputs -no_clocks]; set_output_delay 8 -clock core_clk [all_outputs]
set_driving_cell -lib_cell sky130_fd_sc_hd__inv_2 [all_inputs -no_clocks]; set_load 0.0334 [all_outputs]
if {[info exists ::env(CASE)]} { foreach p $::env(CASE) { set_case_analysis 0 [get_ports $p] } }
puts "SLACK setup [format %.3f [sta::worst_slack_cmd max]] hold [format %.3f [sta::worst_slack_cmd min]]"
report_checks -path_delay max -format end
exit
