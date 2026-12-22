source /work/h1ref/propagate_clock.tcl
puts "FAULTV_SYNCHRONIZER_PATHS_CURRENT_CORNER"
foreach {a z} {_169034_ _169035_ _169035_ _169036_ _165423_ _165424_ _167846_ _167847_ _165335_ _165337_ _165336_ _165338_ wrap_release_0 wrap_release_1 wrap_release_1 wrap_release_2 wrap_release_2 wrap_release_3} {
    report_checks -from [get_pins $a/Q] -to [get_pins $z/D] -path_delay min_max -format full_clock_expanded -digits 6
}
puts "FAULTV_PULSE_PERIOD_CHECKS"
report_check_types -min_pulse_width -min_period -violators -digits 6
puts "FAULTV_REVIEWED_TIMING_COMPLETED"
