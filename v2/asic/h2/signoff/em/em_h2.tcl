# G9 E43 average EM, standalone OpenROAD (the LibreLane IR step builds its corner env in Python, so it cannot be replayed
# from _env.tcl alone). Same inputs as the so2 IRDropReport step: post odb (FillInsertion), TT 025C 1v80 standard-cell and
# SRAM liberty, signoff SDC, nom SPEF, VPWR 1.8 V / VGND 0 V. psm checks every power-grid segment and via against the tech
# LEF DCCURRENTDENSITY AVERAGE limits (sky130 nom tlef). Env: EM_ODB EM_LIBS EM_SDC EM_SPEF EM_OUT, optional EM_SAIF
# (E45 workload activity from the gate-level simulation; default activity when unset), EM_NETS (supply and ground, default VPWR VGND).
read_db $::env(EM_ODB)
foreach lib $::env(EM_LIBS) { read_liberty $lib }
read_sdc $::env(EM_SDC)
read_spef $::env(EM_SPEF)
if {[info exists ::env(EM_SAIF)] && $::env(EM_SAIF) ne ""} { read_saif -scope tb_gls/dut $::env(EM_SAIF); report_activity_annotation }
report_power
lassign [expr {[info exists ::env(EM_NETS)] ? $::env(EM_NETS) : "VPWR VGND"}] vdd gnd
foreach {net v} [list $vdd 1.8 $gnd 0] {
    set_pdnsim_net_voltage -net $net -voltage $v
    puts "+ analyze_power_grid -net $net -enable_em"
    analyze_power_grid -net $net -enable_em -em_outfile $::env(EM_OUT)/em-$net.rpt -voltage_file $::env(EM_OUT)/v-$net.csv
}
puts "EM_TCL_DONE"
