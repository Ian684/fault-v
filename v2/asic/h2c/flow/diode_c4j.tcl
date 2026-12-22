set out $::env(EDIT_DIR)
read_db $::env(BASE_ODB)
set_thread_count 8
set block [ord::get_db_block]
set diode sky130_fd_sc_hd__diode_2
foreach i [$block getInsts] {set original([$i getName]) [[$i getMaster] getName]}
puts "ANT_BEFORE [check_antennas]"
puts "INSERTED [repair_antennas $diode -ratio_margin 0 -diode_only]"
global_connect
set f [open $out/diodes.tsv w]
foreach i [$block getInsts] {
 set name [$i getName]
 set master [[$i getMaster] getName]
 if {[info exists original($name)]} {
  if {$master ne $original($name)} {error "changed $name"}
  unset original($name)
  continue
 }
 if {$master ne $diode} {error "unexpected $name $master"}
 set row [list $name $master [$i getLocation]]
 foreach t [$i getITerms] {
  if {[$t getNet] eq "NULL"} {error "unconnected $name [[$t getMTerm] getName]"}
  lappend row [[$t getMTerm] getName]=[[$t getNet] getName]
 }
 puts $f [join $row "\t"]
}
close $f
if {[array size original]} {error "instances missing"}
write_db $out/inserted.odb
set_debug_level DRT snapshot 1
detailed_route_debug -snapshot_dir $out
detailed_route -droute_end_iter $::env(CAP) -or_seed 42 -verbose 1 -drc_report_iter_step 1 -output_drc $out/continue.drc
write_db $out/final.odb
puts "DRC [detailed_route_num_drvs]"
if {![detailed_route_num_drvs]} {puts "ANT [check_antennas -report_file $out/antenna.rpt]"}
