# Replace the guides of the nets in GUIDES (guides_c4j.py) and write OUT. No wire, cell or connection changes.
read_db $::env(BASE_ODB)
set b [ord::get_db_block]
set tech [$b getTech]
foreach l {li1 met1 met2 met3 met4 met5} {set L($l) [$tech findLayer $l]}
set f [open $::env(GUIDES)]
set last ""
set nets 0
odb::Rect box
while {[gets $f line] >= 0} {
 lassign [split $line "\t"] name layer x0 y0 x1 y1
 if {$name ne $last} {
  set n [$b findNet $name]
  if {$n eq "NULL"} {error "no net $name"}
  foreach g [$n getGuides] {odb::dbGuide_destroy $g}
  set last $name
  incr nets
 }
 box init $x0 $y0 $x1 $y1
 odb::dbGuide_create $n $L($layer) $L($layer) box 0
}
close $f
puts "GUIDED $nets"
write_db $::env(OUT)
