# G6/G7: fv2_seq with CERT_EN=0 (ADR-0021 default), else as G5: fv2_seq (ring table + layer table + ring checks + fv2_dot_engine2) OOC synth + P&R, xc7z020, 10 ns, AW=14, W=16
set part xc7z020clg400-1
foreach p {1 4} {
  create_project -in_memory -part $part
  read_verilog -sv [list ../../rtl/feed/fv2_dot_engine2.sv ../../rtl/state/fv2_ring_chk.sv ../../rtl/bounds/fv2_cert_unit.sv ../../rtl/state/fv2_seq.sv]
  synth_design -top fv2_seq -part $part -mode out_of_context -generic AW=14 -generic P=$p -generic W=16 -generic NR=5 -generic NL=8 -generic CERT_EN=0
  create_clock -name clk -period 10.000 [get_ports clk]
  opt_design; place_design; route_design
  report_utilization -file util_seq_nocert_p$p.rpt
  report_utilization -hierarchical -file util_seq_nocert_p${p}_hier.rpt
  report_timing_summary -file timing_seq_nocert_p$p.rpt -max_paths 3
  close_project
}
puts DONE
