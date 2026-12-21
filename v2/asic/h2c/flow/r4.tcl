set out runs/h2c_r4
read_db inputs/eco_r1_drt_iter41_frozen.odb
set_thread_count 12
set b [ord::get_db_block]
set tech [$b getTech]
proc guide {n l x y X Y} {
 global tech
 set r [$::g getBox]
 $r init $x $y $X $Y
 odb::dbGuide_create $n [$tech findLayer $l] [$tech findLayer $l] $r 0
}
set f [open eco/clear_r2.txt]
set count 0
while {[gets $f name]>=0} {
 set n [$b findNet $name]
 if {$n eq "NULL"} {error $name}
 foreach g [$n getGuides] {
  if {[[$g getLayer] getName] ne "met1" || [$g isJumper]} continue
  set r [$g getBox]
  set x [$r xMin]
  set X [$r xMax]
  set y [$r yMin]
  if {$X-$x<48300 || [$r yMax]-$y!=6900} continue
  set row [expr {$y/6900}]
  if {$row in {345 346 347} && $x<1110900 && $X>1104000} {
   set dest {344 342 340 338 337 339 341 343}
  } elseif {$row in {325 326 327} && $x<1110900 && $X>1104000} {
   set dest {329 331 333 335 332 334 330 336}
  } elseif {$row in {263 264 265} && $x<1800900 && $X>1794000} {
   set dest {260 259 258 257 261 256 255 262}
  } else {continue}
  if {![info exists used($row)]} {set used($row) 0}
  if {$used($row)>=5} continue
  incr used($row)
  set z [expr {6900*[lindex $dest [expr {$count%8}]]}]
  puts "SHIFT $name $x $X $y -> $z"
  guide $n met1 $x $z $X [expr {$z+6900}]
  foreach a [list $x [expr {$X-6900}]] {
   guide $n met2 $a [expr {min($y,$z)}] [expr {$a+6900}] [expr {max($y,$z)+6900}]
   guide $n met1 $a $y [expr {$a+6900}] [expr {$y+6900}]
  }
  odb::dbGuide_destroy $g
  odb::dbWire_destroy [$n getWire]
  incr count
  break
 }
}
close $f
puts "shifted $count"
write_db $out/input.odb
set_debug_level DRT snapshot 1
detailed_route_debug -snapshot_dir $out
detailed_route -droute_end_iter 8 -or_seed 42 -verbose 1 -drc_report_iter_step 1 -output_drc $out/r4.drc
write_db $out/final.odb
puts "DRC [detailed_route_num_drvs]"
if {![detailed_route_num_drvs]} {puts "ANT [check_antennas -report_file $out/antenna.rpt]"}
