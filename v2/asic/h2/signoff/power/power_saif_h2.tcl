# G9 E45 with workload activity: so2 layout, TT library, SDC as signed off (40 ns), SAIF from the C08 gate-level
# simulation (evidence/runs/e45_gls_*). One OpenROAD session per window and RC corner. Env: PW_ODB PW_LIBS PW_SDC PW_SPEF PW_SAIF PW_TAG
read_db $::env(PW_ODB)
foreach lib $::env(PW_LIBS) { read_liberty $lib }
read_sdc $::env(PW_SDC)
read_spef $::env(PW_SPEF)
set_propagated_clock [all_clocks]
read_saif -scope tb_gls/dut $::env(PW_SAIF)
puts "PW_SAIF $::env(PW_TAG)"
report_activity_annotation
report_power -digits 6
set srams [get_cells -hierarchical -filter "ref_name == sky130_sram_2kbyte_1rw1r_32x512_8"]
puts "PW_SRAM_COUNT [llength $srams]"
report_power -instances $srams -digits 6
puts "PW_DONE $::env(PW_TAG)"
