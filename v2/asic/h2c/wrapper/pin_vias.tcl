# One via on every wrapper pin that no cell uses. Caravel fixes the pins as pieces of met2 or met3, and metal without a via is an error on its
# own (m2.x, m3.x); in the finished chip the harness connects them. The via lands on its own small square of the layer below, inside the user
# area, so the frame outside stays as it is. Nothing else changes. BASE_ODB OUT PDK
read_db $::env(BASE_ODB)
set_thread_count 8
set out $::env(OUT); set b [ord::get_db_block]; set tech [ord::get_db_tech]; set die [$b getDieArea]
array set via {met2 M1M2_PR met3 M2M3_PR}; array set count {met2 0 met3 0}
proc middle {a b lo hi} {expr {round((max($a, $lo)+min($b, $hi))/10.0)*5}}
foreach pin [$b getBTerms] {
  set net [$pin getNet]
  if {[$net getSigType] in {POWER GROUND} || [llength [$net getITerms]]} continue
  if {[llength [$net getBTerms]] != 1 || [$net getWire] ne "NULL"} {error "[$pin getName]: unused, but not a single bare pin"}
  set boxes [concat {*}[lmap p [$pin getBPins] {$p getBoxes}]]
  if {[llength $boxes] != 1} {error "[$pin getName]: [llength $boxes] shapes"}
  set box [lindex $boxes 0]; set layer [$box getTechLayer]; set name [$layer getName]
  set x [middle [$box xMin] [$box xMax] [$die xMin] [$die xMax]]; set y [middle [$box yMin] [$box yMax] [$die yMin] [$die yMax]]
  set wire [odb::dbWireEncoder]
  $wire begin [odb::dbWire_create $net]
  $wire newPath $layer ROUTED
  $wire addPoint $x $y
  $wire addTechVia [$tech findVia $via($name)]
  $wire end
  incr count($name)
}
puts "PIN_VIAS met2 $count(met2) met3 $count(met3)"
foreach net {vccd1 vssd1} {check_power_grid -net $net; puts "SUPPLY $net connected"}
set f [open $out/after w]
foreach i [$b getInsts] {puts $f [list [$i getName] [[$i getMaster] getName] [$i getLocation] [$i getOrient]]}
close $f
write_db $out/edit.odb
write_def $out/edit.def
write_verilog $out/edit.nl.v
drt::check_drc -output_file $out/check.drc
puts "ANT [check_antennas -report_file $out/antenna.rpt]"
