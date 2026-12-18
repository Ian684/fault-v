# Clock and reset review proposal

wb_clk_i drives H2, both ports of each SRAM and the wrapper output-enable
pipeline. user_clock2 has no loads. No signal crosses between these clocks.
The [Wishbone bridge](wishbone.md) shares wb_clk_i and the H2 reset
pipe. It registers ACK and read data, gating ACK with cycle, strobe and
reset. Time both directions, including the request-to-SRAM boot path,
the ACK gate and outbound LA bus, against the management clock.

* wb_rst_i asserts the H2 three-stage reset pipe asynchronously. Deassertion
  shifts through three wb_clk_i edges. The independent four-stage wrapper
  pipe keeps pads disabled and LA zero for an extra edge. Assert reset
  through power stabilization with a running clock for synchronous resets.
  Check recovery/removal, reset tree skew and synchronization placement.
* Pad 8 is asynchronous even with a management TX jumper. H2's
  u_loader.u_rx samples rx_meta then rx_sync before decoding.
  Pads 10 and 11 use gpio_meta then gpio_sync. Use stable independent
  levels, never a coherent bus or short event pulses. Preserve both
  chains, constrain the first stages appropriately and time stage-to-stage.
* TX, GPIO, running and boot_error are outputs. External receivers must
  sample UART by bit timing or synchronize levels independently. running
  means the selected boot source released the core, including after a CPU halt.
* LA inputs, unused pads and user_clock2 cannot influence state. Review
  multiword sampling, harness isolation and pad ownership in full-chip DV.
  A stopped WB clock also stops boot and its timeout. Keep frequency fixed.

Review alongside ../h2/CDC_RDC.md after synthesis. No structural CDC,
reset, STA or powered simulation checks have been run for H2C.
