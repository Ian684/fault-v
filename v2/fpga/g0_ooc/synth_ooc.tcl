# G0 microprototype resource estimate: Vivado OOC synthesis (NOT routed, NOT board).
set part xc7z020clg400-1
read_verilog -sv ../../rtl/bounds/fv2_margin_cert.sv
synth_design -top fv2_margin_cert -part $part -mode out_of_context
create_clock -name clk -period 10.000 [get_ports clk]
report_utilization -file util_synth.rpt
report_timing_summary -file timing_synth.rpt -max_paths 5
opt_design
place_design
route_design
report_utilization -file util_routed_ooc.rpt
report_timing_summary -file timing_routed_ooc.rpt -max_paths 5
puts "DONE"
