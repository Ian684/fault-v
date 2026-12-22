# Early look only: SPEF from the filled layout while the sign-off DRC is still running. ODB RULES SPEF
read_db $::env(ODB)
define_process_corner -ext_model_index 0 CURRENT
extract_parasitics -ext_model_file $::env(RULES) -lef_res
write_spef $::env(SPEF)
