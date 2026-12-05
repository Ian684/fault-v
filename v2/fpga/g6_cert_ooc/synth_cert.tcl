# G6 (E30): fv2_seq with the certified head, scheme 0 (pairwise, K=10: 90 accumulators) vs 1 (class, 10x2),
# OOC synth + P&R, xc7z020, 10 ns, AW=14, W=16, P=1, H=16, T=32
set part xc7z020clg400-1
foreach s {0 1} {
  create_project -in_memory -part $part
  read_verilog -sv [list ../../rtl/feed/fv2_dot_engine2.sv ../../rtl/state/fv2_ring_chk.sv ../../rtl/bounds/fv2_cert_unit.sv ../../rtl/state/fv2_seq.sv]
  synth_design -top fv2_seq -part $part -mode out_of_context -generic AW=14 -generic P=1 -generic W=16 -generic NR=5 -generic NL=8 -generic CK=10 -generic CH=16 -generic CSCHEME=$s -generic CT=32
  create_clock -name clk -period 10.000 [get_ports clk]
  opt_design; place_design; route_design
  report_utilization -file util_seq_cert_s$s.rpt
  report_utilization -hierarchical -file util_seq_cert_s${s}_hier.rpt
  report_timing_summary -file timing_seq_cert_s$s.rpt -max_paths 3
  close_project
}
puts DONE
