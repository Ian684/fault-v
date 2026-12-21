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

if {![design_is_routed -verbose]} {error unrouted}
audit $b $out/audit
set_thread_count 8
write_def $out/edit.def
drt::check_drc -output_file $out/check.drc
