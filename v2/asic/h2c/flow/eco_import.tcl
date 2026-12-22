# Apply edits.tsv and patch.def (eco_c4j.py) to BASE_ODB, then check routing, DRC and antennas. EDIT_DIR
set out $::env(EDIT_DIR)
read_db $::env(BASE_ODB)
set_thread_count 8
set b [ord::get_db_block]
proc inst {b name} {
 foreach n [list $name [string map {\[ \\\[ \] \\\]} $name]] {
  set i [$b findInst $n]
  if {$i ne "NULL"} {return $i}
 }
 error "no instance $name"
}
set f [open $out/edits.tsv]
while {[gets $f line] >= 0} {
 set e [split $line "\t"]
 switch [lindex $e 0] {
  NET {odb::dbNet_create $b [lindex $e 1]}
  DEL {
   set i [inst $b [lindex $e 1]]
   foreach t [$i getITerms] {$t disconnect}
   odb::dbInst_destroy $i
  }
  DELNET {odb::dbNet_destroy [$b findNet [lindex $e 1]]}
  INST {
   lassign $e _ name master x y orient
   set i [odb::dbInst_create $b [[ord::get_db] findMaster $master] $name]
   $i setOrient $orient
   $i setLocation $x $y
   $i setPlacementStatus PLACED
   $i setSourceType TIMING
  }
  CONN {
   lassign $e _ name pin net
   set t [[inst $b $name] findITerm $pin]
   set n [$b findNet $net]
   if {$n eq "NULL"} {error "no net $net"}
   $t disconnect
   $t connect $n
  }
 }
}
close $f
global_connect
set tech [$b getTech]
set enc [odb::new_dbWireEncoder]
set active 0
set f [open $out/patch.def]
while {[gets $f line] >= 0} {
 set p [regexp -all -inline {\S+} $line]
 if {[lindex $p 0] eq "-"} {
  if {$active} {$enc end}
  set n [$b findNet [lindex $p 1]]
  if {[$n getWire] ne "NULL"} {odb::dbWire_destroy [$n getWire]}
  $enc begin [odb::dbWire_create $n]
  set active 1
  continue
 }
 $enc newPath [$tech findLayer [lindex $p 1]] ROUTED
 set x 0
 set y 0
 for {set k 2} {$k < [llength $p]} {incr k} {
  set token [lindex $p $k]
  if {$token eq "("} {
   set a [lindex $p [incr k]]
   set c [lindex $p [incr k]]
   if {$a ne "*"} {set x $a}
   if {$c ne "*"} {set y $c}
   set ext [lindex $p [incr k]]
   if {$ext eq ")"} {$enc addPoint $x $y} else {$enc addPoint $x $y $ext; incr k}
  } elseif {$token eq "RECT"} {
   incr k 2
   $enc addRect {*}[lrange $p $k [expr {$k+3}]]
   incr k 4
  } else {
   set via [$tech findVia $token]
   if {$via eq "NULL"} {error "unhandled $line"}
   $enc addTechVia $via
  }
 }
}
if {$active} {$enc end}
close $f
set f [open $out/after w]
foreach i [$b getInsts] {puts $f [list [$i getName] [[$i getMaster] getName] [$i getLocation] [$i getOrient]]}
close $f
write_db $out/edit.odb
write_def $out/edit.def
write_verilog $out/edit.nl.v
puts "ROUTED [design_is_routed -verbose]"
drt::check_drc -output_file $out/check.drc
puts "ANT [check_antennas -report_file $out/antenna.rpt]"
