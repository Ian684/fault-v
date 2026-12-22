# One corner (TT, RC max) for repair iterations: electrical and hold violators. All nine corners: pvt9.sh.
source /e/rcx.tcl
sta::read_liberty $::env(LIB)
sta::read_liberty $::env(SRAM)
read_sdc $::env(SDC)
read_spef $::env(SPEF)
set_propagated_clock [all_clocks]
puts "FAST setup_ws=[sta::format_time [sta::worst_slack_cmd max] 4] hold_ws=[sta::format_time [sta::worst_slack_cmd min] 4] hold_tns=[sta::format_time [sta::total_negative_slack_cmd min] 4] slew_vio=[sta::max_slew_violation_count] cap_vio=[sta::max_capacitance_violation_count]"
report_check_types -max_slew -max_capacitance -violators -digits 4 > $::env(OUT)/max.electrical.rpt
report_checks -path_delay min -slack_max 0.15 -group_path_count 5000 -format summary > $::env(OUT)/hold_sum.rpt
report_checks -path_delay min -group_path_count 3 -format full_clock_expanded -fields {slew cap net} > $::env(OUT)/max.worst_hold.rpt
foreach p [all_inputs -no_clocks] {
    if {[string match wbs_* [get_full_name $p]]} {
        report_checks -path_delay min -from $p -format summary >> $::env(OUT)/port_hold.rpt
    }
}
