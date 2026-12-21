read_db inputs/eco_r1_drt_iter41_frozen.odb
set b [ord::get_db_block]
set f [open eco/guide41 w]
foreach n [$b getNets] {
 foreach g [$n getGuides] {
  set r [$g getBox]
  if {([$r xMin]<1200000 && [$r xMax]>1020000 && [$r yMin]<2480000 && [$r yMax]>2180000)||([$r xMin]<1860000 && [$r xMax]>1740000 && [$r yMin]<1900000 && [$r yMax]>1750000)} {
   puts $f "[$n getName] [[$g getLayer] getName] [$r xMin] [$r yMin] [$r xMax] [$r yMax]"
  }
 }
}
close $f
help detailed_route
help check_antennas
