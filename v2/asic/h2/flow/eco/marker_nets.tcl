# Writes the nets named as sources of the DRC markers of category "DRC - iter $IT" to $OUT (read-only on the odb).
read_db $::env(ODB)
set block [ord::get_db_block]
set top [$block findMarkerCategory "DRC - iter $::env(IT)"]
proc ms {c} { set r [$c getMarkers]; foreach s [$c getMarkerCategories] { set r [concat $r [ms $s]] }; return $r }
set names [dict create]
foreach m [ms $top] {
  foreach s [$m getSources] {
    set n ""
    catch {set n [$s getName]; set t [$s getSigType]; if {$t in {POWER GROUND}} {set n ""}}
    if {$n ne ""} { catch { if {[$s getObjectType] ne "dbNet"} {set n ""} } }
    if {$n ne ""} { dict set names $n 1 }
  }
}
set f [open $::env(OUT) w]; foreach k [lsort [dict keys $names]] { puts $f $k }; close $f
puts "MARKER_NETS [dict size $names]"
