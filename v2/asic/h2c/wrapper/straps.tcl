# The core's 3 um met5 straps out to the wrapper's supply rings (VPWR to vccd1, VGND to vssd1), as assemble.py draws them since 2026-12-23.
# Until then it matched only the DEF spelling "( x * )" and drew none: the rings, which are the supply pins, were connected to nothing
# (w0 to w16; found by the IR step of sign-off ws2). Only the added shapes change. BASE_ODB OUT PDK
read_db $::env(BASE_ODB)
set_thread_count 8
set out $::env(OUT); set b [ord::get_db_block]; set tech [ord::get_db_tech]
set met5 [$tech findLayer met5]; set via [$b findVia ring_corner_3100]
if {$via eq "NULL"} {error "no ring via"}
foreach {name k} {vccd1 0 vssd1 1} {
  set net [$b findNet $name]; set left [expr {-10030-4800*$k}]; set right [expr {2926550+4800*$k}]; set rows {}
  foreach wire [$net getSWires] {
    foreach s [$wire getWires] {
      if {[$s isVia] || [[$s getTechLayer] getName] ne "met5" || [$s yMax]-[$s yMin] != 3000 || [$s getWireShapeType] ne "STRIPE"} continue
      if {[$s xMin] == 63320 && [$s xMax] == 2856760} {lappend rows [$s yMin]}
    }
  }
  if {[llength $rows] < 10} {error "$name: only [llength $rows] whole straps"}
  set wire [lindex [$net getSWires] 0]
  foreach y $rows {
    odb::dbSBox_create $wire $met5 $left $y [expr {63320+1500}] [expr {$y+3000}] STRIPE
    odb::dbSBox_create $wire $met5 [expr {2856760-1500}] $y [expr {$right+3100}] [expr {$y+3000}] STRIPE
    foreach x [list $left $right] {odb::dbSBox_create $wire $via [expr {$x+1550}] [expr {$y+1500}] STRIPE}
  }
  puts "STRAPS $name [llength $rows] rows, both sides"
}
foreach net {vccd1 vssd1} {check_power_grid -net $net; puts "SUPPLY $net connected"}
set f [open $out/after w]
foreach i [$b getInsts] {puts $f [list [$i getName] [[$i getMaster] getName] [$i getLocation] [$i getOrient]]}
close $f
write_db $out/edit.odb
write_def $out/edit.def
write_verilog $out/edit.nl.v
drt::check_drc -output_file $out/check.drc
puts "ANT [check_antennas -report_file $out/antenna.rpt]"
