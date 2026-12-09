# H2 placement ECO at a DRT hotspot (pattern of W24 H1 eco/move_diode.tcl: incremental global route around a native
# placement change). Pads the logic cells inside a box, re-legalizes with native detailed_placement (bounded
# displacement), lets global_route -end_incremental re-plan the dirty nets, clears the wires of every net on a moved
# cell, and writes a new input ODB for a bounded native detailed-route round. No cell is added or removed.
# Env: ECO_ODB OUT_ODB OUT_NETS X0 Y0 X1 Y1 (um) PAD (sites) DISP_X DISP_Y (um) [BLK = shove box + new x]
read_db $::env(ECO_ODB)
set block [ord::get_db_block]
set u [[$block getTech] getDbUnitsPerMicron]
proc census {block} { set n 0; set w 0; foreach i [$block getInsts] { incr n }; foreach x [$block getNets] { if {[$x getWire] != "NULL"} { incr w } }; return [list $n $w] }
set c0 [census $block]
set before [dict create]
foreach i [$block getInsts] { dict set before [$i getName] [$i getLocation] }
set pad {}
foreach i [$block getInsts] {
  set m [$i getMaster]
  if {[$m isBlock] || [$m isFiller] || [$m isEndCap] || [$i isFixed]} continue
  if {[string match "*tap*" [$m getName]] || [string match "*decap*" [$m getName]]} continue
  set bb [$i getBBox]
  if {[$bb xMax] < $::env(X0)*$u || [$bb xMin] > $::env(X1)*$u || [$bb yMax] < $::env(Y0)*$u || [$bb yMin] > $::env(Y1)*$u} continue
  lappend pad $i
}
puts "PLACE_ECO padded_cells=[llength $pad]"
global_route -start_incremental
# optional shove: BLK = "x0 y0 x1 y1 newx" (um). Movable logic cells overlapping the box are moved to x=newx (same row),
# then the native detailed_placement below legalizes them; the box is thereby cleared of logic.
if {[info exists ::env(BLK)] && $::env(BLK) ne ""} {
  lassign $::env(BLK) bx0 by0 bx1 by1 nx
  set ns 0
  foreach i $pad {
    set bb [$i getBBox]
    if {[$bb xMax] <= $bx0*$u || [$bb xMin] >= $bx1*$u || [$bb yMax] <= $by0*$u || [$bb yMin] >= $by1*$u} continue
    $i setLocation [expr {int($nx*$u)}] [$bb yMin]
    incr ns
  }
  puts "PLACE_ECO shoved=$ns box $::env(BLK)"
}
puts "CENSUS after_start_incremental [census $block]"
set padc [get_cells [lmap i $pad {$i getName}]]
set_placement_padding -instances $padc -left $::env(PAD) -right $::env(PAD)
detailed_placement -max_displacement [list $::env(DISP_X) $::env(DISP_Y)]
set_placement_padding -instances $padc -left 0 -right 0
check_placement -verbose
puts "CENSUS after_dpl [census $block]"
set moved {}
foreach i [$block getInsts] { if {[dict get $before [$i getName]] != [$i getLocation]} { lappend moved $i } }
puts "PLACE_ECO moved_cells=[llength $moved]"
global_route -end_incremental
puts "CENSUS after_end_incremental [census $block]"
# global_route -end_incremental above also dropped the wires of many unrelated nets in this working copy, so the output
# is built from a FRESH copy of the input checkpoint: only the moved cells' locations and the guides of their nets are
# transplanted; every other net keeps its detailed-routing wires and guides untouched.
set db1 [odb::dbDatabase_create]
odb::read_db $db1 $::env(ECO_ODB)
set b1 [[$db1 getChip] getBlock]
set t1 [$db1 getTech]
foreach i $moved {
  set j [$b1 findInst [$i getName]]
  $j setOrient [$i getOrient]
  set loc [$i getLocation]
  $j setLocation [lindex $loc 0] [lindex $loc 1]
  $j setPlacementStatus PLACED
}
set names [dict create]
set ng 0
foreach i $moved {
  foreach it [$i getITerms] {
    set n [$it getNet]
    if {$n eq "NULL" || [$n getSigType] in {POWER GROUND}} continue
    if {[dict exists $names [$n getName]]} continue
    dict set names [$n getName] 1
    set n1 [$b1 findNet [$n getName]]
    set w [$n1 getWire]; if {$w != "NULL"} { odb::dbWire_destroy $w }
    foreach g [$n1 getGuides] { odb::dbGuide_destroy $g }
    foreach g [$n getGuides] {
      set vl [$g getViaLayer]
      set vl1 [expr {$vl eq "NULL" ? "NULL" : [$t1 findLayer [$vl getName]]}]
      set g1 [odb::dbGuide_create $n1 [$t1 findLayer [[$g getLayer] getName]] $vl1 [$g getBox] [$g isCongested]]
      $g1 setIsConnectedToTerm [$g isConnectedToTerm]
      $g1 setIsJumper [$g isJumper]
      incr ng
    }
  }
}
set f [open $::env(OUT_NETS) w]; foreach k [lsort [dict keys $names]] { puts $f $k }; close $f
set c1 [census $b1]
if {[lindex $c0 0] != [lindex $c1 0]} { error "PLACE_ECO: cell count changed $c0 -> $c1" }
puts "PLACE_ECO cleared_nets=[dict size $names] guides_transplanted=$ng insts/routed_nets before=$c0 after=$c1"
if {[file exists $::env(OUT_ODB)]} { error "PLACE_ECO: $::env(OUT_ODB) exists" }
odb::write_db $db1 $::env(OUT_ODB)
puts "PLACE_ECO_OK"
