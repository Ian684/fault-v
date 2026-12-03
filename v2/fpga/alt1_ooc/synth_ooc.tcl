# Alt-1 G0: OOC synth + place/route, xc7z020, 10 ns. Engine vs Fault-V 1.0 accelerator (same flow, same clock).
# NOT an integrated SoC build; memories are outside both modules.
set part xc7z020clg400-1
foreach {top files} [list \
  fv2_dot_engine [list ../../rtl/feed/fv2_dot_engine.sv] \
  fault_v_accelerator [list ../../../final/design/rtl/fault_v_pkg.sv ../../../final/design/rtl/a_stream_pkg.sv ../../../final/design/rtl/fault_v_job_regs.sv ../../../final/design/rtl/custom_exec.sv ../../../final/design/rtl/fault_v_dot_pipeline.sv ../../../final/design/rtl/fault_v_accelerator.sv]] {
  create_project -in_memory -part $part
  read_verilog -sv $files
  synth_design -top $top -part $part -mode out_of_context
  create_clock -name clk -period 10.000 [get_ports clk]
  opt_design; place_design; route_design
  report_utilization -file util_${top}.rpt
  report_timing_summary -file timing_${top}.rpt -max_paths 3
  close_project
}
puts DONE
