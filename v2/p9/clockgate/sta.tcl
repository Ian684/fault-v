# Timing at TT with an ideal clock, including the setup and hold checks of the clock-gating cells; rewrites the netlist in OpenSTA's format.
# With SAIF set: power with the activity of one window of the gate-level run.
foreach l {lib.lib sram.lib} { read_liberty $l }
read_verilog $::env(NET); link_design fault_v_h2c_top; read_sdc constraints.sdc
if {[info exists ::env(SAIF)]} {
  read_saif -scope tb_gls/dut $::env(SAIF); report_activity_annotation; report_power -digits 6
  set srams [get_cells -filter "ref_name == sky130_sram_2kbyte_1rw1r_32x512_8"]; puts "SRAMS [llength $srams]"; report_power -instances $srams -digits 6
  puts "GCLK_CELLS"; set icg [get_cells -filter "ref_name =~ *dlclkp*"]; puts "ICG [llength $icg]"
  if {[llength $icg]} { report_power -instances $icg -digits 6 }
  exit
}
report_worst_slack -max; report_worst_slack -min; report_tns; report_check_types -max_slew -max_capacitance -violators > $::env(TAG).drv
set gates [get_pins -of_objects [get_cells -filter "ref_name =~ *dlclkp*"] -filter "name == GATE"]
puts "GATE_PINS [llength $gates]"
if {[llength $gates]} { report_checks -path_delay max -to $gates -format end; report_checks -path_delay min -to $gates -format end }
write_verilog $::env(TAG).sta.v
exit
