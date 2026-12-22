# PRESILICON P1: SDF for gate-level simulation of the signed-off so2 layout (same inputs as P3 pvt_sta_h2.tcl).
# Corners: tt+RC nom, ff+RC min (fast, hold), ss+RC max (slow, setup). SRAM: TT liberty in every corner (only one shipped).
# Env as pvt_sta_h2.tcl plus SD_OUT (output dir) and SD_TAG (file name prefix, the sign-off tag).
read_db $::env(PV_ODB)
foreach {pvt rc} {tt nom ff min ss max} {
    sta::read_liberty $::env(PV_LIB_$pvt)
    sta::read_liberty $::env(PV_SRAM)
    read_sdc $::env(PV_SDC)
    read_spef $::env(PV_SPEF_$rc)
    set_propagated_clock [all_clocks]
    puts "SD pvt=$pvt rc=$rc setup_ws=[sta::format_time [sta::worst_slack_cmd max] 4] hold_ws=[sta::format_time [sta::worst_slack_cmd min] 4]"
    write_sdf -no_timestamp -include_typ -digits 4 $::env(SD_OUT)/$::env(SD_TAG)_${pvt}_${rc}.sdf
}
puts "SD_DONE"
