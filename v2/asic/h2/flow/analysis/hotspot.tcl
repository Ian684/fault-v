# Nets/instances/pins involved in the final-iteration DRC markers, and macro pins near the hotspot (read-only).
read_db $::env(ODB)
set block [ord::get_db_block]
set top [$block findMarkerCategory "DRC - iter $::env(IT)"]
set srcs [dict create]
proc ms {c} { set r [$c getMarkers]; foreach s [$c getMarkerCategories] { set r [concat $r [ms $s]] }; return $r }
foreach m [ms $top] {
  foreach s [$m getSources] {
    set n ""
    catch {set n "net:[$s getName]"}
    if {$n eq ""} { catch {set n "inst:[$s getName]"} }
    if {$n eq ""} { catch {set n "iterm:[[$s getInst] getName]/[[$s getMTerm] getName]"} }
    if {$n eq ""} { catch {set n "bterm:[$s getName]"} }
    dict incr srcs $n
  }
}
foreach k [lsort [dict keys $srcs]] { puts "SRC [dict get $srcs $k] $k" }
set inst [$block findInst {u_soc.u_dmem.banks\[2\].u_sram}]
foreach it [$inst getITerms] {
  set net [$it getNet]
  if {$net eq "NULL"} continue
  set bb [$it getBBox]
  set x [expr {[$bb xMin]/1000.0}]; set y [expr {[$bb yMin]/1000.0}]
  if {$x > 1500 && $y < 1960} { puts "PIN [[$it getMTerm] getName] $x $y [$net getName]" }
}
set n 0
foreach i [$block getInsts] {
  set bb [$i getBBox]
  set x0 [expr {[$bb xMin]/1000.0}]; set y0 [expr {[$bb yMin]/1000.0}]; set x1 [expr {[$bb xMax]/1000.0}]; set y1 [expr {[$bb yMax]/1000.0}]
  if {$x1 > 1650 && $x0 < 1725 && $y1 > 1865 && $y0 < 1900} { incr n; if {![string match "*FILLER*" [$i getName]] && ![string match "*TAP*" [$i getName]] && ![string match "*fill*" [[$i getMaster] getName]] && ![string match "*tap*" [[$i getMaster] getName]]} { puts "INST [$i getName] [[$i getMaster] getName] $x0 $y0" } }
}
puts "insts_in_box $n"
foreach o [$block getObstructions] { set bb [$o getBBox]; puts "OBS [[$bb getTechLayer] getName] [expr {[$bb xMin]/1000.0}] [expr {[$bb yMin]/1000.0}] [expr {[$bb xMax]/1000.0}] [expr {[$bb yMax]/1000.0}]" }
foreach b [$block getBlockages] { set bb [$b getBBox]; puts "BLK [expr {[$bb xMin]/1000.0}] [expr {[$bb yMin]/1000.0}] [expr {[$bb xMax]/1000.0}] [expr {[$bb yMax]/1000.0}]" }
