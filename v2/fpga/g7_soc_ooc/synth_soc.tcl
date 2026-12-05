# G7 (E35 DSE): the whole Fault-V 2.0 SoC (fault_v_soc: host core + 1.0 periphery + fv2_seq + memory regions + MMIO)
# OOC synth + place + route on xc7z020clg400-1 at 10 ns. SRAM macros -> rtl/fpga/sky130_sram_fpga.sv (block RAM).
# Usage: vivado -mode batch -source synth_soc.tcl -tclargs <tag> <core dir under rtl/> [GENERIC=VALUE ...]
#   core "v1:<dir>" synthesizes the 1.0 SoC of that directory (its own fault_v_soc.sv, no 2.0 blocks) as the reference.
set part xc7z020clg400-1
set tag  [lindex $argv 0]
set core [lindex $argv 1]
set gens [lrange $argv 2 end]
set R ../../rtl
set v1 0
if {[string match v1:* $core]} { set v1 1; set core [string range $core 3 end] }
set files [list $R/$core/fault_v_pkg.sv $R/$core/a_stream_pkg.sv]
foreach f [lsort [glob $R/$core/*.sv]] {
  set b [file tail $f]
  if {$b ni {fault_v_pkg.sv a_stream_pkg.sv fault_v_soc.sv fault_v_asic_top.sv}} { lappend files $f }
}
if {$v1} {
  lappend files $R/$core/fault_v_soc.sv $R/fpga/sky130_sram_fpga.sv
} else {
  lappend files $R/feed/fv2_dot_engine2.sv $R/state/fv2_ring_chk.sv $R/bounds/fv2_cert_unit.sv $R/state/fv2_seq.sv \
    $R/soc/fv2_mem.sv $R/soc/fv2_mmio.sv $R/soc/fv2_soc.sv $R/fpga/sky130_sram_fpga.sv
}
create_project -in_memory -part $part
read_verilog -sv $files
# generics: K:V, K=V, or K V (vivado.bat splits arguments at '=', so K=V arrives as two words)
set g {}
for {set i 0} {$i < [llength $gens]} {incr i} {
  set a [lindex $gens $i]
  if {[string first : $a] >= 0} { set kv [string map {: =} $a]
  } elseif {[string first = $a] >= 0} { set kv $a
  } else { incr i; set kv "$a=[lindex $gens $i]" }
  lappend g -generic $kv
}
puts "GENERICS $g"
synth_design -top fault_v_soc -part $part -mode out_of_context {*}$g
create_clock -name clk -period 10.000 [get_ports clk]
opt_design; place_design; route_design
report_utilization -file util_$tag.rpt
report_utilization -hierarchical -hierarchical_depth 2 -file util_${tag}_hier.rpt
report_timing_summary -file timing_$tag.rpt -max_paths 3
puts "DONE $tag"
