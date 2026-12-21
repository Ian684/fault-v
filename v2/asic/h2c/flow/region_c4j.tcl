# Trial planning in memory, preserving detailed wires on disk.
read_db runs/h2c_r19/edit.odb
set_thread_count 4
foreach n [[ord::get_db_block] getNets] {
 if {[$n getSigType] in {POWER GROUND}} continue
 if {[$n getWire] ne "NULL"} {odb::dbWire_destroy [$n getWire]}
 foreach g [$n getGuides] {odb::dbGuide_destroy $g}
}
help set_global_routing_region_adjustment
set_routing_layers -signal met1-met5 -clock met4-met5
set_macro_extension 0
set_global_routing_layer_adjustment met1-met5 0.0
foreach box {{1083 2379 1125 2392} {1083 2252 1125 2260} {1785 1812 1815 1821}} {
 foreach l {met1 met2} {
  set_global_routing_region_adjustment $box -layer $l -adjustment 0.30
 }
}
global_route -verbose -congestion_iterations 30 -congestion_report_file runs/h2c_r21c/congestion.rpt
write_guides runs/h2c_r21c/region.guide
