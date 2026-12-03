# G2: M1 (single-port, DUAL=0) vs M2 (dual-port, DUAL=1) engine, OOC synth+P&R, xc7z020, 10 ns (memories excluded)
set part xc7z020clg400-1
foreach d {0 1} {
  create_project -in_memory -part $part
  read_verilog -sv ../../rtl/feed/fv2_dot_engine.sv
  synth_design -top fv2_dot_engine -part $part -mode out_of_context -generic DUAL=$d
  create_clock -name clk -period 10.000 [get_ports clk]
  opt_design; place_design; route_design
  report_utilization -file util_engine_dual$d.rpt
  report_timing_summary -file timing_engine_dual$d.rpt -max_paths 3
  close_project
}
puts DONE
