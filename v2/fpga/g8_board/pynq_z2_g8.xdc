# Fault-V 2.0 G8 PYNQ-Z2 pins (same pins as the 1.0 board build: BTN0, LD0-3, the 1.0 UART TX pin).
# The only PL clock is PS FCLK0, constrained by the processing_system7 IP. The I/O below are slow, asynchronous
# board signals: BTN0 enters a two-flop synchronizer (fv2_board_impl btn_s), the LEDs and UART TX have no timing
# relationship to an external device, so their port paths are declared false paths (the legal async exceptions).
set_property -dict {PACKAGE_PIN D19 IOSTANDARD LVCMOS33} [get_ports btn_reset]
set_property -dict {PACKAGE_PIN R14 IOSTANDARD LVCMOS33} [get_ports {led[0]}]
set_property -dict {PACKAGE_PIN P14 IOSTANDARD LVCMOS33} [get_ports {led[1]}]
set_property -dict {PACKAGE_PIN N16 IOSTANDARD LVCMOS33} [get_ports {led[2]}]
set_property -dict {PACKAGE_PIN M14 IOSTANDARD LVCMOS33} [get_ports {led[3]}]
set_property -dict {PACKAGE_PIN W14 IOSTANDARD LVCMOS33} [get_ports uart_tx]
set_false_path -from [get_ports btn_reset]
set_false_path -to [get_ports {led[*]}]
set_false_path -to [get_ports uart_tx]
