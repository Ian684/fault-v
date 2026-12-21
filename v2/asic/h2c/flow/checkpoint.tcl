read_db [glob runs/h2_eco_r1/01*/drt_iter42.odb]
set b [ord::get_db_block]
set wired 0
foreach n [$b getNets] {if {[$n getWire] ne "NULL"} {incr wired}}
puts "r1/42 cells [llength [$b getInsts]] routed $wired"
puts "is_routed [design_is_routed -verbose]"
set_thread_count 8
drt::check_drc -output_file eco/check42.drc
