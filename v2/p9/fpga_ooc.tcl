# One P9 core in the SoC on xc7z020clg400-1, out of context: synthesis, placement, routing. No bitstream, no block design.
# vivado -mode batch -source fpga_ooc.tcl -tclargs <tag> <period ns> <file with the source list>       called by fpga_ooc.py
lassign $argv tag period list
set_param general.maxThreads 2
set f [open $list]; set files [split [string trim [read $f]] "\n"]; close $f
create_project -in_memory -part xc7z020clg400-1
read_verilog -sv $files
set d [expr {$tag eq "debug" ? {-verilog_define FV_JTAG=1} : {}}]
synth_design -top fault_v_soc -part xc7z020clg400-1 -mode out_of_context -generic CPU_REQ_REG=1 -generic CPU_REQ_DEC=1 {*}$d
create_clock -name clk -period $period [get_ports clk]
opt_design; place_design; phys_opt_design; route_design
report_utilization -file $tag.util
report_timing_summary -max_paths 3 -file $tag.timing
report_route_status -file $tag.route
puts "RESULT $tag [get_property SLACK [get_timing_paths -max_paths 1]] [get_property SLACK [get_timing_paths -hold -max_paths 1]]"
