# One standard-cell corner over the three RC corners. SRAM stays TT (the macro has no other liberty). Env: ODB OUT PVT LIB SRAM SDC
read_db $::env(ODB)
foreach rc {min nom max} {
    sta::read_liberty $::env(LIB)
    sta::read_liberty $::env(SRAM)
    read_sdc $::env(SDC)
    read_spef $::env(OUT)/$rc.spef
    set_propagated_clock [all_clocks]
    puts "PV pvt=$::env(PVT) rc=$rc setup_ws=[sta::format_time [sta::worst_slack_cmd max] 4] setup_tns=[sta::format_time [sta::total_negative_slack_cmd max] 4] hold_ws=[sta::format_time [sta::worst_slack_cmd min] 4] hold_tns=[sta::format_time [sta::total_negative_slack_cmd min] 4] slew_vio=[sta::max_slew_violation_count] cap_vio=[sta::max_capacitance_violation_count]"
    set o $::env(OUT)/$::env(PVT)_$rc
    report_check_types -max_slew -max_capacitance -violators -digits 4 > $o.electrical.rpt
    report_checks -path_delay min -slack_max 0.1 -group_path_count 5000 -format summary > $o.hold_sum.rpt
    # the worst path of every Wishbone input, read from the pin (one search instead of one per input and side)
    foreach {side file} {slack_min hold_sum slack_max setup_wb} {
        set f [open $o.$file.rpt a]
        foreach p [all_inputs -no_clocks] {
            if {[string match wbs_* [get_full_name $p]]} {puts $f "[get_full_name $p] (input) any (path) [format %.4f [get_property $p $side]]"}
        }
        close $f
    }
    report_checks -path_delay max -to [get_ports wbs_*_o*] -group_path_count 40 -format summary >> $o.setup_wb.rpt
    report_checks -path_delay max -slack_max 0 -group_path_count 5000 -format summary > $o.setup_sum.rpt
    report_checks -path_delay max -group_path_count 2 -format full_clock_expanded -fields {slew cap net} > $o.worst_setup.rpt
}
# Planning list at RC max: every pin (SRAM clock and data pins too) against a limit inside the 1.5 ns. Last, because it stays set.
set_max_transition 1.42 [current_design]
report_check_types -max_slew -violators -digits 4 > $o.near.rpt
