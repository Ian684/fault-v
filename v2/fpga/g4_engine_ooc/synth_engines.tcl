# G4 (E21): dataflow candidates, OOC synth + place/route, xc7z020, 10 ns, same flow/clock; memories outside.
#  d0  fv2_dot_engine DUAL=1 (G2 M2 engine: raw int32, scalar bias)
#  d1  fv2_dot_engine2 P=1 (fused bias table + RQNT8 + ReLU + pack)
#  d2  fv2_dot_engine2 P=4 (D1 + 4 channel lanes, lane-interleaved weights)
# AW = 14 for all three.
set part xc7z020clg400-1
foreach {tag top file generics} {
  d0 fv2_dot_engine  ../../rtl/feed/fv2_dot_engine.sv  {AW=14 DUAL=1}
  d1 fv2_dot_engine2 ../../rtl/feed/fv2_dot_engine2.sv {AW=14 P=1}
  d2 fv2_dot_engine2 ../../rtl/feed/fv2_dot_engine2.sv {AW=14 P=4}
} {
  create_project -in_memory -part $part
  read_verilog -sv $file
  set g {}
  foreach kv $generics { lappend g -generic $kv }
  synth_design -top $top -part $part -mode out_of_context {*}$g
  create_clock -name clk -period 10.000 [get_ports clk]
  opt_design; place_design; route_design
  report_utilization -file util_$tag.rpt
  report_timing_summary -file timing_$tag.rpt -max_paths 3
  close_project
}
puts DONE
