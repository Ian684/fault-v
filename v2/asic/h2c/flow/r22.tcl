set out runs/h2c_r22
read_db runs/h2c_r20/final.odb
set_thread_count 8
set b [ord::get_db_block]
set t [$b getTech]
set names {{u_soc.u_dmem.bank_data\[182\]} {u_soc.m_req_wdata\[90\]}}
set f [open runs/h2c_r21c/region.guide]
set n NULL
set count 0
while {[gets $f line]>=0} {
 if {$line eq ")"} {set n NULL; continue}
 if {$line in $names} {
  set n [$b findNet $line]
  puts "replan $line"
  set gs [$n getGuides]
  set rect [[lindex $gs 0] getBox]
  foreach g $gs {odb::dbGuide_destroy $g}
  odb::dbWire_destroy [$n getWire]
  incr count
 } elseif {$n ne "NULL" && $line ne "("} {
  lassign $line x y X Y layer
  $rect init $x $y $X $Y
  set l [$t findLayer $layer]
  odb::dbGuide_create $n $l $l $rect 0
 }
}
close $f
if {$count!=2} {error "guide mismatch"}
foreach name $names {puts "$name [llength [[$b findNet $name] getGuides]] guides"}
write_db $out/input.odb
set_debug_level DRT snapshot 1
detailed_route_debug -snapshot_dir $out
detailed_route -droute_end_iter 4 -or_seed 42 -verbose 1 -drc_report_iter_step 1 -output_drc $out/replan.drc
write_db $out/final.odb
puts "DRC [detailed_route_num_drvs]"
if {![detailed_route_num_drvs]} {puts "ANT [check_antennas -report_file $out/antenna.rpt]"}
