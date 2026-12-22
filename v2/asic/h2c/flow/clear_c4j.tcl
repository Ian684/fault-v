# Clear whole nets on a routed checkpoint, then route only what is open. MODE=clear for detached_c4j.sh.
# Net names, one per line without escapes, in $EDIT_DIR.nets (beside the run directory). PG nets are refused.
set out $::env(EDIT_DIR)
read_db $::env(BASE_ODB)
set_thread_count 8
puts "ANT_BASE [check_antennas -report_file $out/antenna_base.rpt]"
set b [ord::get_db_block]
set f [open $out.nets]; set names [split [string trim [read $f]] "\n"]; close $f
foreach name $names {
 set net NULL
 foreach c [list $name [string map {\[ \\\[ \] \\\]} $name]] {
  set net [$b findNet $c]
  if {$net ne "NULL"} break
 }
 if {$net eq "NULL"} {error "no net $name"}
 if {[$net getSigType] in {POWER GROUND}} {error "refusing PG net $name"}
 if {[$net getWire] ne "NULL"} {odb::dbWire_destroy [$net getWire]}
 puts "CLEARED $name guides [llength [$net getGuides]]"
}
set_debug_level DRT snapshot 1
detailed_route_debug -snapshot_dir $out
detailed_route -droute_end_iter $::env(CAP) -or_seed 42 -verbose 1 -drc_report_iter_step 1 -output_drc $out/continue.drc
write_db $out/final.odb
puts "DRC [detailed_route_num_drvs]"
puts "ANT [check_antennas -report_file $out/antenna.rpt]"
