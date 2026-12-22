# New database from the assembled wrapper DEF, with the same LEF views as the core; then the usual checks. IN OUT PDK
read_lef $::env(PDK)/libs.ref/sky130_fd_sc_hd/techlef/sky130_fd_sc_hd__nom.tlef
read_lef $::env(PDK)/libs.ref/sky130_fd_sc_hd/lef/sky130_fd_sc_hd.lef
read_lef /work/macros/sky130_sram_2kbyte_1rw1r_32x512_8.antenna.lef
read_def $::env(IN)
set_thread_count 8
set out $::env(OUT)
set b [ord::get_db_block]
add_global_connection -net vccd1 -pin_pattern {^(VPWR|VPB|vccd1)$} -power
add_global_connection -net vssd1 -pin_pattern {^(VGND|VNB|vssd1)$} -ground
global_connect
puts "INSTS [llength [$b getInsts]] NETS [llength [$b getNets]] PORTS [llength [$b getBTerms]]"
set f [open $out/after w]
foreach i [$b getInsts] {puts $f [list [$i getName] [[$i getMaster] getName] [$i getLocation] [$i getOrient]]}
close $f
write_db $out/edit.odb
write_def $out/edit.def
write_verilog $out/edit.nl.v
drt::check_drc -output_file $out/check.drc
puts "MARKERS written"
puts "ANT [check_antennas -report_file $out/antenna.rpt]"
