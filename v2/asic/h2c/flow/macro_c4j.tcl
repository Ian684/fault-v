read_db runs/h2c_r15/edit.odb
set b [ord::get_db_block]
foreach inst [$b getInsts] {
 if {![$inst isBlock]} continue
 set m [$inst getMaster]
 puts "[$m getName]"
 foreach r [$m getObstructions] {
  set layer [[$r getTechLayer] getName]
  dict incr shapes $layer
  set area [expr {double([$r xMax]-[$r xMin])*([$r yMax]-[$r yMin])/1e6}]
  if {$area>5000} {puts "$layer area $area"}
 }
 puts $shapes
 break
}
