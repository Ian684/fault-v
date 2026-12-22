# Sign-off constraints of user_project_wrapper with H2C at 25 MHz.
# Numbers: openlane/user_project_wrapper/signoff.sdc of the ChipFoundry caravel_user_project template (retrieved there from Caravel).
# Stricter than the template: no 2-cycle paths through cyc/stb/ack. DERATE (percent, default 0) is the template's OCV derate.
# io_in, io_out and io_oeb are asynchronous (template IO_SYNC 0): UART, GPIO and status pins enter through synchronizers.
create_clock [get_ports wb_clk_i] -name clk -period 40.0
set_propagated_clock [all_clocks]
set_clock_uncertainty 0.25 [get_clocks clk]
set_clock_transition 0.15 [get_clocks clk]
set_max_transition 1.5 [current_design]
if {[info exists ::env(DERATE)] && $::env(DERATE) != 0} {
    set_timing_derate -early [expr {1-$::env(DERATE)/100.0}]
    set_timing_derate -late [expr {1+$::env(DERATE)/100.0}]
}
set_clock_latency -source -max 5.57 [get_clocks clk]
set_clock_latency -source -min 4.65 [get_clocks clk]
set_input_transition 0.61 [get_ports wb_clk_i]
set_input_delay 20.0 -clock clk [get_ports wb_rst_i]
foreach {port dmax dmin tmax tmin} {
    wbs_sel_i[*] 3.17 1.19 0.18 0.09   wbs_we_i 3.74 1.65 0.14 0.09   wbs_adr_i[*] 3.89 0.79 0.92 0.07
    wbs_stb_i 4.13 1.86 0.15 0.15      wbs_dat_i[*] 4.61 1.04 0.84 0.07   wbs_cyc_i 4.74 1.69 0.17 0.09
    la_data_in[*] 1.87 0.18 0.86 0.07  la_oenb[*] 1.89 0.30 0.97 0.06
} {
    set_input_delay -max $dmax -clock clk [get_ports $port]
    set_input_delay -min $dmin -clock clk [get_ports $port]
    set_input_transition -max $tmax [get_ports $port]
    set_input_transition -min $tmin [get_ports $port]
}
set_input_transition -max 0.38 [get_ports io_in[*]]
set_input_transition -min 0.05 [get_ports io_in[*]]
foreach {port dmax dmin} {user_irq[*] 0.7 0   la_data_out[*] 1.0 0   wbs_dat_o[*] 3.62 1.13   wbs_ack_o 8.41 1.37} {
    set_output_delay -max $dmax -clock clk [get_ports $port]
    set_output_delay -min $dmin -clock clk [get_ports $port]
}
set_load 0.19 [all_outputs]
