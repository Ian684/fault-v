# PRESILICON P6 (DFM): sensitivity of so2 timing to extra wire delay (a bound for metal-fill coupling, which OpenRCX
# cannot extract from the KLayout-filled GDS). All net delays are scaled by F (early and late), corners as P3.
read_db $::env(PV_ODB)
foreach {pvt rc per} {tt nom 40 ss max 45 ff min 40} {
    sta::read_liberty $::env(PV_LIB_$pvt)
    sta::read_liberty $::env(PV_SRAM)
    read_sdc $::env(PV_SDC)
    create_clock -name core_clk -period $per [get_ports clk]
    read_spef $::env(PV_SPEF_$rc)
    set_propagated_clock [all_clocks]
    foreach f {1.0 1.1 1.2 1.5 2.0} {
        set_timing_derate -net_delay -early $f
        set_timing_derate -net_delay -late $f
        puts "FM pvt=$pvt rc=$rc period=$per net_factor=$f setup_ws=[sta::format_time [sta::worst_slack_cmd max] 4] hold_ws=[sta::format_time [sta::worst_slack_cmd min] 4]"
    }
    unset_timing_derate
}
puts "FM_DONE"
