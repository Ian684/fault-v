# G3 (E18): CPU candidates, OOC synth + place/route, xc7z020, 10 ns, same flow/clock. Memories are outside all cores.
#  v1     Fault-V 1.0 multi-cycle core (RV32I + DOT4ACC/MAC16/RQNT8), final/design/rtl (read-only source)
#  zmmul  same core + Zmmul (MUL/MULH/MULHSU/MULHU), v2/rtl/v1_zmmul
#  pico   PicoRV32 ef203c2b in the B4 configuration (FAST_MUL, DIV, barrel shifter, dual-port regs, counters)
set part xc7z020clg400-1
proc sv_files {dir} {
  set f [list $dir/fault_v_pkg.sv $dir/a_stream_pkg.sv]
  foreach x [lsort [glob $dir/*.sv]] { if {[file tail $x] ni {fault_v_pkg.sv a_stream_pkg.sv}} { lappend f $x } }
  return $f
}
foreach {tag top files generics} [list \
  v1    fault_v_cpu [sv_files ../../../final/design/rtl] {} \
  zmmul fault_v_cpu [sv_files ../../rtl/v1_zmmul] {} \
  pico  picorv32    [list ../../../../external/picorv32/picorv32.v] \
        {ENABLE_FAST_MUL=1 ENABLE_DIV=1 BARREL_SHIFTER=1 ENABLE_REGS_DUALPORT=1 COMPRESSED_ISA=0 ENABLE_COUNTERS=1}] {
  create_project -in_memory -part $part
  if {$tag eq "pico"} { read_verilog $files } else { read_verilog -sv $files }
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
