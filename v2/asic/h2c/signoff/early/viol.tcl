# TT violators with full lists, three RC corners. Same env as pvt_sta_h2.tcl.
read_db $::env(PV_ODB)
foreach rc {nom min max} {
    sta::read_liberty $::env(PV_LIB_tt)
    sta::read_liberty $::env(PV_SRAM)
    read_sdc $::env(PV_SDC)
    read_spef $::env(PV_SPEF_$rc)
    set_propagated_clock [all_clocks]
    report_check_types -max_slew -max_capacitance -max_fanout -violators -digits 4 > $::env(OUT)/$rc.electrical.rpt
    report_checks -path_delay min -slack_max 0 -group_count 3000 -format end > $::env(OUT)/$rc.hold.rpt
    report_checks -path_delay max -slack_max 0 -group_count 3000 -format end > $::env(OUT)/$rc.setup.rpt
    report_checks -path_delay max -group_count 3 -format full_clock_expanded -fields {slew cap net} > $::env(OUT)/$rc.worst_setup.rpt
    report_checks -path_delay min -group_count 3 -format full_clock_expanded -fields {slew cap net} > $::env(OUT)/$rc.worst_hold.rpt
    report_clock_skew > $::env(OUT)/$rc.skew.rpt
}
