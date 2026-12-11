# Read-only: print an instance's master, location and the instances within 6 um of it (DRT-1231 diagnosis).
read_db $::env(ODB)
set block [ord::get_db_block]
set dbu [$block getDbUnitsPerMicron]
set i [$block findInst $::env(INST)]
set b [$i getBBox]
puts "PROBE $::env(INST) [[$i getMaster] getName] [$i getPlacementStatus] [$i getOrient] [expr {[$b xMin]/double($dbu)}] [expr {[$b yMin]/double($dbu)}] [expr {[$b xMax]/double($dbu)}] [expr {[$b yMax]/double($dbu)}]"
set m [expr {6*$dbu}]
foreach o [$block getInsts] {
  set c [$o getBBox]
  if {[$c xMax] < [$b xMin]-$m || [$c xMin] > [$b xMax]+$m || [$c yMax] < [$b yMin]-$m || [$c yMin] > [$b yMax]+$m} continue
  if {$o == $i} continue
  puts "NEAR [$o getName] [[$o getMaster] getName] [expr {[$c xMin]/double($dbu)}] [expr {[$c yMin]/double($dbu)}] [expr {[$c xMax]/double($dbu)}] [expr {[$c yMax]/double($dbu)}]"
}
foreach ob [$block getObstructions] { set c [$ob getBBox]
  if {[$c xMax] < [$b xMin]-$m || [$c xMin] > [$b xMax]+$m || [$c yMax] < [$b yMin]-$m || [$c yMin] > [$b yMax]+$m} continue
  puts "OBS [[$c getTechLayer] getName] [expr {[$c xMin]/double($dbu)}] [expr {[$c yMin]/double($dbu)}] [expr {[$c xMax]/double($dbu)}] [expr {[$c yMax]/double($dbu)}]" }
