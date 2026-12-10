# G10 (E11): CV32E40P v1.8.3 (360d2728) OOC synth + place/route, xc7z020, 10 ns.
# Same part, clock and flow as g3_cpu_ooc/synth_cpus.tcl (PicoRV32 B4 row).
# cv32e40p_core, FPU=0, ZFINX=0, NUM_MHPMCOUNTERS=1; B5P: COREV_PULP=0, B5: COREV_PULP=1.
# Clock gate replaced by a pass-through (cv32e40p_fpga_clock_gate.sv).
set part xc7z020clg400-1
# Passes run so far (results in this folder): 10 ns, 15/21 ns (WNS -0.239/-0.147), 16/22 ns.
if {![info exists ::passes]} { set ::passes {b5p 0 10.000 b5 1 10.000 b5p_16ns 0 16.000 b5_22ns 1 22.000} }
set R ../../../../external/cv32e40p/rtl
set files [list $R/include/cv32e40p_apu_core_pkg.sv $R/include/cv32e40p_fpu_pkg.sv $R/include/cv32e40p_pkg.sv]
foreach m {if_stage cs_registers register_file_ff load_store_unit id_stage aligner decoder compressed_decoder fifo \
           prefetch_buffer hwloop_regs mult int_controller ex_stage alu_div alu ff_one popcnt apu_disp controller \
           obi_interface prefetch_controller sleep_unit core} { lappend files $R/cv32e40p_$m.sv }
lappend files cv32e40p_fpga_clock_gate.sv
# Pass 1: 10 ns (same as PicoRV32). Pass 2: relaxed period near 10 - WNS of pass 1, to confirm closure.
foreach {tag pulp per} $::passes {
  create_project -in_memory -part $part
  read_verilog -sv $files
  set_property include_dirs [list $R/include] [current_fileset]
  synth_design -top cv32e40p_core -part $part -mode out_of_context -generic COREV_PULP=$pulp -generic FPU=0
  create_clock -name clk -period $per [get_ports clk_i]
  opt_design; place_design; route_design
  report_utilization -file util_$tag.rpt
  report_timing_summary -file timing_$tag.rpt -max_paths 3
  close_project
}
puts DONE
