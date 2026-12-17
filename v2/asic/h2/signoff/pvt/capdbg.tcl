read_db $::env(PV_ODB)
sta::read_liberty $::env(PV_LIB_tt)
sta::read_liberty $::env(PV_SRAM)
read_sdc $::env(PV_SDC)
read_spef $::env(PV_SPEF_max)
set_propagated_clock [all_clocks]
report_check_types -max_capacitance -violators -digits 4
