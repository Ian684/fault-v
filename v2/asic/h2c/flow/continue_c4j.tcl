set out $::env(EDIT_DIR)
read_db $::env(BASE_ODB)
set_thread_count 8
set_debug_level DRT snapshot 1
detailed_route_debug -snapshot_dir $out
detailed_route -droute_end_iter $::env(CAP) -or_seed 42 -verbose 1 -drc_report_iter_step 1 -output_drc $out/continue.drc
write_db $out/final.odb
puts "DRC [detailed_route_num_drvs]"
if {![detailed_route_num_drvs]} {puts "ANT [check_antennas -report_file $out/antenna.rpt]"}
