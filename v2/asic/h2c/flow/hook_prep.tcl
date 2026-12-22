# Usage: hook_c4j.sh. Diodes listed in failed.txt (no stub found) are left out.
# Put the diodes chosen by repair_antennas (INSERTED odb) into the clean routed odb (BASE_ODB) and keep every wire.
set out $::env(EDIT_DIR)
read_db $::env(BASE_ODB)
set b [ord::get_db_block]
proc place {b name x y orient net} {
 set new [odb::dbInst_create $b [[ord::get_db] findMaster sky130_fd_sc_hd__diode_2] $name]
 $new setOrient $orient
 $new setLocation $x $y
 $new setPlacementStatus PLACED
 $new setSourceType TIMING
 set n [$b findNet $net]
 if {$n eq "NULL"} {error "no net $net"}
 [$new findITerm DIODE] connect $n
}
set skip {}
if {[file exists $out/failed.txt]} {set f [open $out/failed.txt]; while {[gets $f l] >= 0} {lappend skip [lindex [split $l] 0]}; close $f}
set added 0
if {[info exists ::env(INSERTED)] && $::env(INSERTED) ne ""} {
 set d2 [odb::dbDatabase_create]
 odb::read_db $d2 $::env(INSERTED)
 foreach i [[[$d2 getChip] getBlock] getInsts] {
  set name [$i getName]
  set mine [$b findInst $name]
  if {$mine ne "NULL"} {
   if {[$mine getLocation] ne [$i getLocation] || [$mine getOrient] ne [$i getOrient]} {error "moved $name"}
   continue
  }
  if {$name in $skip} continue
  place $b $name {*}[$i getLocation] [$i getOrient] [[[$i findITerm DIODE] getNet] getName]
  incr added
 }
} elseif {[file exists $out/diodes.tsv]} {
 set f [open $out/diodes.tsv]
 while {[gets $f l] >= 0} {
  lassign [split $l "\t"] name master xy pin orient
  place $b $name {*}$xy $orient [string range $pin 6 end]
  incr added
 }
 close $f
}
global_connect
puts "ADDED $added"
set f [open $out/after w]
foreach i [$b getInsts] {puts $f [list [$i getName] [[$i getMaster] getName] [$i getLocation] [$i getOrient]]}
close $f
write_db $out/base.odb
write_def $out/edit.def
