# Caravel UART smoke test (untested)

Use a disposable, provisioned ChipFoundry caravel_user_project tree.
Stage the wrapper and pad defaults as in [floorplan.md](../floorplan.md).
For RTL simulation replace the example project in the RTL file list with
the H2 sources in config.json order, using the functional dual-port SRAM
model in place of blackbox.v. Compile SystemVerilog with package support.
Keep the harness defines ahead of the wrapper. For GL use the powered
wrapper netlist, cell libraries and matching SRAM model instead of H2 RTL.

1. Copy h2c_boot/ into verilog/dv/cocotb/ and append
   `from h2c_boot.h2c_boot import h2c_boot` to cocotb_tests.py there.
2. Set design_info.yaml roots for the local installation. Use the default
   undivided harness clock and confirm env.clk tracks wb_clk_i 1:1.
   Check the installed caravel_cocotb API for drive_gpio_in(pad, value)
   and monitor_gpio(high, low) before running. Adjust the pad adapter if needed.
3. In verilog/dv/cocotb run `caravel_cocotb -t h2c_boot -tag h2c_rtl`.
   Inspect both the firmware build and cocotb result. Repeat with the
   shuttle's GL configuration after hardening.

Management firmware configures pads and signals readiness on management GPIO.
Cocotb supplies serial data directly on 8 with no 6-to-8 jumper. A bad CRC
must leave execution disabled. A valid retry must run and transmit K on 9
with a valid stop bit. This exercises neither management UART transmission
nor the board jumper. Add a management-sender run, timeout/reset cases,
LA readback and power sequencing before P5 acceptance.
