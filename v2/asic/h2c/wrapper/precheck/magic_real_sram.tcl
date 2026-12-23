# magic_real_sram.tcl: repeats the Magic rule check at the places in AREAS (um) with the SRAM as drawn in the GDS (run by magic_controls.sh)
# ChipFoundry's script uses the PDK's abstract of the SRAM, whose metal blockage is larger than the real metal. An error that is gone here belongs to the abstract.
# The areas hold only the edge of a memory: the inside of the OpenRAM macro has its own errors with these rules and is not judged.
gds noduplicates no
gds read $::env(GDS)
magic::suspendall
load user_project_wrapper; select top cell; expand
drc euclidean on; drc style drc(full)
set f [open $::env(OUT) w]
proc check {name b} {
  lassign $b x1 y1 x2 y2; box ${x1}um ${y1}um ${x2}um ${y2}um
  drc check; set n 0
  foreach {why boxes} [drc listall why] { incr n [llength $boxes]; puts $::f "$name\t$b\t[llength $boxes]\t$why" }
  if {$n == 0} { puts $::f "$name\t$b\t0\t-" }
  flush $::f
}
foreach b [split $::env(AREAS) ,] { check real $b }
# control: a 3.02 um wide metal 4 plate 0.35 um beside the supply strap of the memory at (1118.28, 1836.80)
box 1794.91um 2240um 1797.93um 2246um; paint m4
check real_control {1790 2238 1802 2248}
close $f
exit 0
