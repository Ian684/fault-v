# PRESILICON P3 on the signed-off so2 layout: standard cells at tt_025C_1v80, ss_100C_1v60, ff_n40C_1v95 x RC nom/min/max.
# The SRAM macro ships only a TT 1.8 V 25 C liberty, so the macro stays TT in every corner (stated limitation).
# Env: PV_ODB PV_SDC PV_SRAM PV_LIB_{tt,ss,ff} PV_SPEF_{nom,min,max} PV_PERIOD (optional, default from SDC).
read_db $::env(PV_ODB)
foreach pvt {tt ss ff} {
    foreach rc {nom min max} {
        sta::read_liberty $::env(PV_LIB_$pvt)
        sta::read_liberty $::env(PV_SRAM)
        read_sdc $::env(PV_SDC)
        if {[info exists ::env(PV_PERIOD)]} { create_clock -name core_clk -period $::env(PV_PERIOD) [get_ports clk] }
        read_spef $::env(PV_SPEF_$rc)
        set_propagated_clock [all_clocks]
        puts "PV pvt=$pvt rc=$rc setup_ws=[sta::format_time [sta::worst_slack_cmd max] 4] setup_tns=[sta::format_time [sta::total_negative_slack_cmd max] 4] hold_ws=[sta::format_time [sta::worst_slack_cmd min] 4] hold_tns=[sta::format_time [sta::total_negative_slack_cmd min] 4] slew_vio=[sta::max_slew_violation_count] cap_vio=[sta::max_capacitance_violation_count]"
    }
}
puts "PV_DONE"
