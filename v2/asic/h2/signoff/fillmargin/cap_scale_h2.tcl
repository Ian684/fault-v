# PRESILICON P6 (DFM): timing with all extracted capacitances scaled by F (bound for metal-fill coupling).
# Env as pvt_sta_h2.tcl plus FM_SPEF_DIR holding <rc>_<F>.spef.
read_db $::env(PV_ODB)
# FM_POINTS / FM_FACTORS override the default sweep (e.g. FM_POINTS="ss max 47").
set points {tt nom 40 ss max 45 ff min 40}; if {[info exists ::env(FM_POINTS)]} { set points $::env(FM_POINTS) }
set factors {raw 1.0 1.1 1.2 1.5}; if {[info exists ::env(FM_FACTORS)]} { set factors $::env(FM_FACTORS) }
foreach {pvt rc per} $points {
    # raw = the extracted SPEF unchanged; 1.0 = passed through the scaler (control: must equal raw).
    foreach f $factors {
        sta::read_liberty $::env(PV_LIB_$pvt)
        sta::read_liberty $::env(PV_SRAM)
        read_sdc $::env(PV_SDC)
        create_clock -name core_clk -period $per [get_ports clk]
        read_spef $::env(FM_SPEF_DIR)/${rc}_${f}.spef
        set_propagated_clock [all_clocks]
        puts "FC pvt=$pvt rc=$rc period=$per cap_factor=$f setup_ws=[sta::format_time [sta::worst_slack_cmd max] 4] hold_ws=[sta::format_time [sta::worst_slack_cmd min] 4] slew_vio=[sta::max_slew_violation_count] cap_vio=[sta::max_capacitance_violation_count]"
    }
}
puts "FC_DONE"
