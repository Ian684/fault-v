# H2 manual repair round (copied unchanged from W24 H1 eco/drt_eco.tcl) (H0 routing/scripts/drt_antenna_intervention.tcl pattern): optionally insert native diodes,
# clear the wires of a chosen set of whole nets, then run a bounded native detailed route and record DRC + antenna.
# Env: ECO_CLEAR_NETS (file, one net per line, may be empty), ECO_ITERS, ECO_REPAIR_ANTENNA (0/1).
source $::env(SCRIPTS_DIR)/openroad/common/io.tcl
read_current_odb
set_thread_count $::env(DRT_THREADS)
set block [ord::get_db_block]
set diode_cell [lindex [split $::env(DIODE_CELL) /] 0]
if {[info exists ::env(ECO_REPAIR_ANTENNA)] && $::env(ECO_REPAIR_ANTENNA)} {
    set before [check_antennas]
    puts "ECO_ANTENNA_BEFORE_REPAIR $before"
    set margin $::env(DRT_ANTENNA_REPAIR_MARGIN)
    if {[info exists ::env(ECO_ANT_MARGIN)] && $::env(ECO_ANT_MARGIN) ne ""} { set margin $::env(ECO_ANT_MARGIN) }
    puts "ECO_ANTENNA_MARGIN $margin"
    # ECO_ANT_MODE: diode_only (default, the original behaviour), jumper_only, or both (OpenROAD's default: jumpers, then diodes)
    set mode diode_only
    if {[info exists ::env(ECO_ANT_MODE)] && $::env(ECO_ANT_MODE) ne ""} { set mode $::env(ECO_ANT_MODE) }
    puts "ECO_ANTENNA_MODE $mode"
    switch $mode {
        diode_only { set cumulative [repair_antennas $diode_cell -ratio_margin $margin -diode_only] }
        jumper_only { set cumulative [repair_antennas $diode_cell -ratio_margin $margin -jumper_only] }
        both { set cumulative [repair_antennas $diode_cell -ratio_margin $margin] }
        default { error "ECO: bad ECO_ANT_MODE $mode" }
    }
    global_connect
    puts "ECO_NATIVE_DIODES_INSERTED $cumulative"
}
set cleared 0
if {[info exists ::env(ECO_CLEAR_NETS)] && [file size $::env(ECO_CLEAR_NETS)] > 0} {
    set f [open $::env(ECO_CLEAR_NETS)]; set names [split [string trim [read $f]] "\n"]; close $f
    foreach name $names {
        # DRT reports escape bus brackets (a\[3\]); try the name as given, unescaped, then escaped
        set net "NULL"
        foreach cand [list $name [string map {"\\\[" "\[" "\\\]" "\]"} $name] [string map {"\[" "\\\[" "\]" "\\\]"} $name]] {
            set net [$block findNet $cand]
            if {$net != "NULL"} break
        }
        if {$net == "NULL"} { error "ECO: no net $name" }
        if {[$net getSigType] == "POWER" || [$net getSigType] == "GROUND"} { error "ECO: refusing to clear PG net $name" }
        set w [$net getWire]
        if {$w != "NULL"} { odb::dbWire_destroy $w; incr cleared }
    }
}
puts "ECO_CLEARED_NETS $cleared"
write_db $::env(STEP_DIR)/eco_input.odb
set_debug_level DRT snapshot 1
detailed_route_debug -snapshot_dir $::env(STEP_DIR)
detailed_route -droute_end_iter $::env(ECO_ITERS) -or_seed 42 -verbose 1 -drc_report_iter_step 1 \
    -output_drc $::env(STEP_DIR)/$::env(DESIGN_NAME).drc
set drc [detailed_route_num_drvs]
write_db $::env(STEP_DIR)/eco_final.odb
set ant [check_antennas]
set f [open $::env(STEP_DIR)/eco_result.json w]
puts $f "{\"native_DRC\": $drc, \"antenna_nets\": $ant, \"cleared_nets\": $cleared, \"iterations\": $::env(ECO_ITERS)}"
close $f
puts "ECO_RESULT DRC=$drc antenna=$ant cleared=$cleared"
write_views
