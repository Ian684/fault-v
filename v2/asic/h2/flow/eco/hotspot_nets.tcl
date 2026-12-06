# Writes the signal nets attached to placed logic cells inside a box (um) to $OUT, for drt_eco.tcl to clear.
# Skips power/ground and clock nets and nets with more than $MAXFO terminals. Env: ODB OUT X0 Y0 X1 Y1 MAXFO.
read_db $::env(ODB)
set block [ord::get_db_block]
set names [dict create]
set ncell 0
foreach i [$block getInsts] {
  set m [$i getMaster]
  if {[$m isBlock] || [$m isFiller] || [$m isEndCap]} continue
  if {[string match "*tap*" [$m getName]] || [string match "*decap*" [$m getName]] || [string match "*fill*" [$m getName]]} continue
  set bb [$i getBBox]
  if {[$bb xMax]/1000.0 < $::env(X0) || [$bb xMin]/1000.0 > $::env(X1) || [$bb yMax]/1000.0 < $::env(Y0) || [$bb yMin]/1000.0 > $::env(Y1)} continue
  incr ncell
  foreach it [$i getITerms] {
    set n [$it getNet]
    if {$n eq "NULL"} continue
    if {[$n getSigType] in {POWER GROUND CLOCK}} continue
    if {[llength [$n getITerms]] > $::env(MAXFO)} continue
    dict set names [$n getName] 1
  }
}
set f [open $::env(OUT) w]; foreach k [lsort [dict keys $names]] { puts $f $k }; close $f
puts "HOTSPOT cells=$ncell nets=[dict size $names]"
