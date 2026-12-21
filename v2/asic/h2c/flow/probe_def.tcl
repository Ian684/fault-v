help read_def
read_db [glob runs/h2_eco_r1/01*/drt_iter42.odb]
set t [ord::get_db_tech]
foreach via [$t getVias] {
 if {![string match "*PR*" [$via getName]]} continue
 foreach box [$via getBoxes] {
 puts "[$via getName] [[$box getTechLayer] getName] [$box xMin] [$box yMin] [$box xMax] [$box yMax]"
 }
}
foreach l [$t getLayers] {
 if {[$l getRoutingLevel]} {puts "[$l getName] [$l getWidth] [$l getSpacing]"}
}
