source /work/h1ref/propagate_clock.tcl
puts "FAULTV_SYNCHRONIZER_PATHS_CURRENT_CORNER"
foreach {a z} {_126508_ _126509_ _126509_ _126510_ _123901_ _123902_ _123813_ _123815_ _123814_ _123816_} {
    report_checks -from [get_pins $a/Q] -to [get_pins $z/D] -path_delay min_max -format full_clock_expanded -digits 6
}
puts "FAULTV_PULSE_PERIOD_CHECKS"
report_check_types -min_pulse_width -min_period -violators -digits 6
puts "FAULTV_REVIEWED_TIMING_COMPLETED"
