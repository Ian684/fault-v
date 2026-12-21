# Trial planning in memory, preserving detailed wires on disk.
read_db runs/h2c_r20/final.odb
set_thread_count 4
foreach n [[ord::get_db_block] getNets] {
 if {[$n getSigType] in {POWER GROUND}} continue
 if {[$n getWire] ne "NULL"} {odb::dbWire_destroy [$n getWire]}
 foreach g [$n getGuides] {odb::dbGuide_destroy $g}
}
set out runs/h2c_r27
set_routing_layers -signal met1-met5 -clock met4-met5
set_macro_extension 0
set_global_routing_layer_adjustment met1-met5 0.0
foreach box {{1083 2379 1125 2392} {1083 2252 1125 2260} {1785 1812 1815 1821}} {
 foreach l {met1 met2} {
  set_global_routing_region_adjustment $box -layer $l -adjustment 0.30
 }
}
global_route -verbose -congestion_iterations 30 -congestion_report_file $out/congestion.rpt
write_guides $out/region.guide

write_db $out/grt.odb
set_thread_count 8
set_debug_level DRT snapshot 1
detailed_route_debug -snapshot_dir $out
detailed_route -droute_end_iter 64 -or_seed 42 -verbose 1 -drc_report_iter_step 1 -output_drc $out/route.drc
write_db $out/final.odb
puts "DRC [detailed_route_num_drvs]"

