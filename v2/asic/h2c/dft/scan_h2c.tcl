# PRESILICON P4 on H2C: scan insertion on the H2C core netlist (fault_v_h2c_top, h2c_s3) with OpenROAD DFT, same as v2/asic/h2d/scan_h2d.tcl.
# Env: D_LIB (sky130_fd_sc_hd tt lib), D_SRAM_LIB, D_TLEF, D_LEF, D_SRAM_LEF, D_NET (s1 netlist), D_OUT, D_CHAINS
read_lef $::env(D_TLEF)
read_lef $::env(D_LEF)
read_lef $::env(D_SRAM_LEF)
read_liberty $::env(D_LIB)
read_liberty $::env(D_SRAM_LIB)
read_verilog $::env(D_NET)
link_design fault_v_h2c_top
create_clock -name core_clk -period 40 [get_ports clk]
set_dft_config -max_chains $::env(D_CHAINS) -clock_mixing clock_mix
report_dft_config
scan_replace
execute_dft_plan
report_dft_plan -verbose
write_verilog $::env(D_OUT)/h2c_scan.nl.v
puts "H2C_SCAN_DONE"
