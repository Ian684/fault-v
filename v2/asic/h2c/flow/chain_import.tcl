set out $::env(EDIT_DIR)
read_db $::env(BASE_ODB)
set b [ord::get_db_block]
proc audit {b path} {
 set f [open $path w]
 foreach i [$b getInsts] {
  puts $f [list [$i getName] [[$i getMaster] getName] [$i getLocation] [$i getOrient]]
 }
 foreach n [$b getNets] {
  set pins {}
  foreach it [$n getITerms] {lappend pins [list [[$it getInst] getName] [[$it getMTerm] getName]]}
  foreach bt [$n getBTerms] {lappend pins [$bt getName]}
  puts $f [list [$n getName] [lsort $pins] [expr {[$n getWire] ne "NULL"}]]
 }
 close $f
}
audit $b $out/before
set tech [$b getTech]
set enc [odb::new_dbWireEncoder]
set f [open $out/patch.def]
set active 0
while {[gets $f line]>=0} {
 set p [regexp -all -inline {\S+} $line]
 if {[lindex $p 0] eq "-"} {
  if {$active} {$enc end}
  set n [$b findNet [lindex $p 1]]
  odb::dbWire_destroy [$n getWire]
  $enc begin [odb::dbWire_create $n]
  set active 1
  continue
 }
 if {[lindex $p 0] eq "+"} {set p [lrange $p 1 end]}
 if {[lindex $p 0] ni {ROUTED NEW}} continue
 set layer [$tech findLayer [lindex $p 1]]
 $enc newPath $layer ROUTED
 set x 0
 set y 0
 for {set k 2} {$k<[llength $p]} {incr k} {
  set token [lindex $p $k]
  if {$token eq ";"} break
  if {$token eq "("} {
   set a [lindex $p [incr k]]
   set c [lindex $p [incr k]]
   if {$a ne "*"} {set x $a}
   if {$c ne "*"} {set y $c}
   set ext [lindex $p [incr k]]
   if {$ext eq ")"} {$enc addPoint $x $y} else {
    $enc addPoint $x $y $ext
    incr k
   }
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
audit $b $out/after
if {![design_is_routed -verbose]} {error unrouted}
set a [open $out/before]
set z [open $out/after]
if {[read $a] ne [read $z]} {error inventory}
close $a
close $z
write_db $out/edit.odb
write_def $out/edit.def
write_verilog $out/edit.nl.v
set_thread_count 8
drt::check_drc -output_file $out/check.drc
