read_db runs/h2c_r5/edit.odb
set b [ord::get_db_block]
set f [open runs/h2c_r5/check.drc]
while {[gets $f s]>=0} {
 if {[regexp {srcs: net:([^ ]+)$} $s -> n]} {
  gets $f s
  if {![string match "*li1" $s]} continue
  foreach t [[$b findNet $n] getITerms] {
   set r [$t getBBox]
   puts "$n [[$t getInst] getName] [[$t getMTerm] getName] [$r xMin] [$r yMin] [$r xMax] [$r yMax]"
  }
 }
}
