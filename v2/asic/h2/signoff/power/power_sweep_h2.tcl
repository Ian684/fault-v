# G9 E45 on the signed-off so2 layout: (1) power at the default activity with logic/SRAM split, (2) sensitivity to the
# global input/register activity, (3) clock sweep 40/50 MHz (and the 25 MHz reference) with the same SDC except the
# period, 3 RC corners (nom/min/max SPEF), TT library. Env: PW_ODB PW_LIBS PW_SDC PW_SPEF_{nom,min,max}.
read_db $::env(PW_ODB)
foreach lib $::env(PW_LIBS) { read_liberty $lib }
proc load {period corner} {
    read_sdc $::env(PW_SDC)
    if {$period ne ""} { create_clock -name core_clk -period $period [get_ports clk] }
    read_spef $::env(PW_SPEF_$corner)
    set_propagated_clock [all_clocks]
}
load "" nom
puts "PW_DEFAULT_ACTIVITY"
report_power -digits 6
set srams [get_cells -hierarchical -filter "ref_name == sky130_sram_2kbyte_1rw1r_32x512_8"]
puts "PW_SRAM_COUNT [llength $srams]"
report_power -instances $srams -digits 6
foreach a {0.05 0.1 0.2 0.3 0.5} {
    set_power_activity -global -activity $a
    set_power_activity -input -activity $a
    puts "PW_ACTIVITY $a"
    report_power -digits 6
}
foreach period {40.0 25.0 20.0} {
    foreach corner {nom min max} {
        load $period $corner
        puts "PW_CLOCK period=$period corner=$corner setup_ws=[sta::format_time [sta::worst_slack_cmd max] 4] hold_ws=[sta::format_time [sta::worst_slack_cmd min] 4] tns=[sta::format_time [sta::total_negative_slack_cmd max] 4]"
    }
}
puts "PW_DONE"
