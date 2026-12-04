# G4 (ADR-0019): Zmmul core with pipelined custom_exec; same flow/part/clock as fpga/g3_cpu_ooc/synth_cpus.tcl
set part xc7z020clg400-1
set dir ../../rtl/v1_zmmul_p
set f [list $dir/fault_v_pkg.sv $dir/a_stream_pkg.sv]
foreach x [lsort [glob $dir/*.sv]] { if {[file tail $x] ni {fault_v_pkg.sv a_stream_pkg.sv}} { lappend f $x } }
create_project -in_memory -part $part
read_verilog -sv $f
synth_design -top fault_v_cpu -part $part -mode out_of_context
create_clock -name clk -period 10.000 [get_ports clk]
opt_design; place_design; route_design
report_utilization -file util_zmmul_p.rpt
report_timing_summary -file timing_zmmul_p.rpt -max_paths 5
report_timing -to [get_cells -hier -filter {IS_SEQUENTIAL && NAME !~ "u_custom/*"}] -max_paths 3 -file timing_zmmul_p_noncustom.rpt
close_project
puts DONE
