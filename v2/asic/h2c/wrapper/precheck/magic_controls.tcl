# magic_controls.tcl: does the Magic rule check of the precheck find a spacing error and a latch-up error in our wrapper? (run by magic_controls.sh)
# Loads the GDS the way ChipFoundry's magic_drc_check.tcl does (SRAM as the PDK's abstract, style drc(full)) and lists the errors in a few areas:
#   clean      the areas as they are: no error expected
#   spacing    two metal 5 squares 0.5 um apart drawn into the first area: met5.2 expected
#   latchup    the tap cells without their tap diffusion (in memory only): LU.2 and LU.3 expected
gds noduplicates yes
load $::env(PDKDIR)/libs.ref/sky130_sram_macros/maglef/sky130_sram_2kbyte_1rw1r_32x512_8.mag
load (UNNAMED)
gds read $::env(GDS)
magic::suspendall
set areas {{1400 1700 1500 1800} {1500 1800 1600 1900} {100 100 200 200}}
set f [open $::env(OUT) w]
proc top {} { load user_project_wrapper; select top cell; expand; drc euclidean on; drc style drc(full) }
proc area {b} { lassign $b x1 y1 x2 y2; box ${x1}um ${y1}um ${x2}um ${y2}um }
proc check {name} {
  foreach b $::areas {
    area $b; drc check; set r [drc listall why]; set n 0
    foreach {why boxes} $r { incr n [llength $boxes]; puts $::f "$name\t$b\t[llength $boxes]\t$why" }
    if {$n == 0} { puts $::f "$name\t$b\t0\t-" }
    flush $::f
  }
}
top; check clean
box 1440um 1740um 1442um 1742um; paint m5
box 1442.5um 1740um 1444.5um 1742um; paint m5
check spacing
box 1440um 1740um 1444.5um 1742um; erase m5
load sky130_fd_sc_hd__tapvpwrvgnd_1; select top cell
puts $f "tap cell\t[box values]\t-\tdiffusion erased in memory"
erase nsd,psd,nsc,psc
top; check latchup
close $f
exit 0
