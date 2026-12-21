proc rect {r} {list [$r xMin] [$r yMin] [$r xMax] [$r yMax]}
proc local {r} {
 lassign [rect $r] x y X Y
 expr {($X>1020000 && $x<1200000 && $Y>2180000 && $y<2480000)||($X>1740000 && $x<1850000 && $Y>1780000 && $y<1870000)}
}
foreach k {41 26 29} {
 set db [odb::dbDatabase_create]
 if {$k==41} {set path inputs/eco_r1_drt_iter41_frozen.odb} else {set path [glob runs/h2_eco_r3/01*/drt_iter$k.odb]}
 odb::read_db $db $path
 set b [[$db getChip] getBlock]
 set f [open eco/local$k w]
 foreach i [$b getInsts] {
  if {![local [$i getBBox]]} continue
  puts $f "cell [rect [$i getBBox]] [[$i getMaster] getName] [$i getName] [$i isFixed]"
  foreach it [$i getITerms] {
   set n [$it getNet]
   if {$n eq "NULL" || [$n getSigType] in {POWER GROUND}} continue
   if {[$i isBlock] && ![local [$it getBBox]]} continue
   puts $f "pin [rect [$it getBBox]] [$i getName] [[$it getMTerm] getName] [$n getName]"
  }
 }
 foreach o [$b getBlockages] {if {[local [$o getBBox]]} {puts $f "blk [rect [$o getBBox]]"}}
 foreach o [$b getObstructions] {set r [$o getBBox]; if {[local $r]} {puts $f "obs [rect $r] [[$r getTechLayer] getName]"}}
 foreach n [$b getNets] {
  if {[$n getSigType] ni {POWER GROUND}} continue
  foreach sw [$n getSWires] {foreach r [$sw getWires] {
   if {![$r isVia] && [local $r]} {puts $f "pg [rect $r] [[$r getTechLayer] getName]"}
  }}
 }
 set g [$b getGCellGrid]
 foreach l {met1 met2} {
  set layer [[$db getTech] findLayer $l]
  foreach x [$g getGridX] {
   if {$x<1020000 || $x>1200000} continue
   foreach y [$g getGridY] {
    if {$y<2180000 || $y>2480000} continue
    set a [$g getXIdx $x]
    set c [$g getYIdx $y]
    puts $f "grid $x $y $l [$g getCapacity $layer $a $c] [$g getUsage $layer $a $c]"
   }
  }
 }
 close $f
 puts "done $k"
}
