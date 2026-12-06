# Lists DRC markers stored in a detailed-routing checkpoint (read-only): category, layer, bbox.
read_db $::env(ODB)
set block [ord::get_db_block]
set dbu [[$block getTech] getDbUnitsPerMicron]
set out [open $::env(OUT) w]
proc walk {cat depth} {
  global out dbu
  foreach m [$cat getMarkers] {
    set b [$m getBBox]
    set layer ""
    catch {set layer [[$m getTechLayer] getName]}
    puts $out "[[$cat getTopCategory] getName]|[$cat getName]\t$layer\t[expr {[$b xMin]/double($dbu)}]\t[expr {[$b yMin]/double($dbu)}]\t[expr {[$b xMax]/double($dbu)}]\t[expr {[$b yMax]/double($dbu)}]"
  }
  foreach sub [$cat getMarkerCategories] { walk $sub [expr {$depth+1}] }
}
foreach c [$block getMarkerCategories] { walk $c 0 }
close $out
puts "die: [[$block getDieArea] xMax] [[$block getDieArea] yMax] dbu=$dbu"
foreach inst [$block getInsts] { if {[[$inst getMaster] isBlock]} { set bb [$inst getBBox]; puts "macro [$inst getName] [expr {[$bb xMin]/double($dbu)}] [expr {[$bb yMin]/double($dbu)}] [expr {[$bb xMax]/double($dbu)}] [expr {[$bb yMax]/double($dbu)}]" } }
