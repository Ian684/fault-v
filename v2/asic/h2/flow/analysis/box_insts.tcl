# Count non-filler/tap instances overlapping a box (um) in an odb (read-only). env: ODB, BOX="x0 y0 x1 y1"
read_db $::env(ODB)
set b [ord::get_db_block]
lassign $::env(BOX) x0 y0 x1 y1
set n 0
foreach i [$b getInsts] {
  set m [[$i getMaster] getName]
  if {[[$i getMaster] getType] eq "BLOCK"} continue
  set q [$i getBBox]
  if {[$q xMax]/1000.0 > $x0 && [$q xMin]/1000.0 < $x1 && [$q yMax]/1000.0 > $y0 && [$q yMin]/1000.0 < $y1} { incr n; puts "IN [$i getName] $m" }
}
puts "count $n"
