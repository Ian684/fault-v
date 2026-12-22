# P5 / H2C

Interface and boot notes. Pads and boot are still a draft for the owner. Results of the routed and signed layout are in the
[datasheet](../../docs/datasheet/H2C_DATASHEET.md), open points in the [limits](../../docs/datasheet/LIMITS.md#h2c), the layout work in
[HOTSPOT_R4.md](flow/HOTSPOT_R4.md) and [wrapper/](wrapper/). The [wrapper](rtl/user_project_wrapper.v) uses the ChipFoundry
caravel_user_project port list and instantiates [fault_v_h2c_top](rtl/fault_v_h2c_top.sv)
(2026-12-18, Claude): the H2 ASIC top with the H2T SoC (compile with the H2T source list), uart_rx also feeding the
H2T UART RX, and trap_cause on LA[127:96]. The H2 RTL is unchanged. Scan is not in the layout ([dft/RESULTS.md](dft/RESULTS.md)).
The [Wishbone bridge](wishbone.md) at 0x3000_0000 supports management
IMEM/DMEM loading, core release and bidirectional stream access. UART
remains the reset default. WB boot needs no TX jumper. See
[run_wb.py](tests/run_wb.py) for the standalone RTL regression.

* [Draft pin and LA map](pinmap.md) and [CSV](pinmap.csv)
* [Clock, reset and CDC review](cdc.md)
* [Floorplan and staging](floorplan.md) and [draft LibreLane config](config.json)
* [Untested cocotb and management firmware scaffold](tests/README.md)

## Boot from management flash via UART

1. Fit an external jumper from management TX mprj_io[6] to H2 RX [8].
   Use a pull-up on RX and a common ground. Disconnect any other TX
   driver. For a host loader remove the jumper and drive 8 directly.
   Monitor 9 as the program TX. There is no internal UART loopback.
2. Boot management firmware from flash with the H2 image in its payload.
   Hold WB reset during power-up. Run wb_clk_i at a stable 25 MHz for
   nominal 115200 baud (217 clocks/bit). At another frequency use
   f_WB / 217, including about 184332 baud at 40 MHz. Check divider error.
3. Follow ChipFoundry verilog/dv/cocotb/hello_world_uart for pad 6
   (GPIO_MODE_MGMT_STD_OUTPUT and UART_enableTX). Configure 8–17 as
   in tests/h2c_boot/h2c_boot.c and load the settings together. Enable
   the user interface. Wait for stable idle high before transmitting.
   Use binary byte writes with TX ready checks, including embedded zeros.
   If the UART divider cannot match, bit-bang 6 from a cycle-timed
   management routine. Verify timing on the pad first.
4. Send 8N1, LSB first. Frame is hex `46 56 01 00`, little-endian
   16-bit word count (1–4096), that many little-endian 32-bit words,
   then little-endian CRC-32 of payload alone (zlib.crc32). SYNC0 waits
   indefinitely. Keep gaps inside the frame below BOOT_TIMEOUT_CLKS
   (25,000,000 clocks, one second at 25 MHz).
5. The loader writes IMEM from address zero before CRC validation and
   zero-fills remaining words on success. It cannot directly load DMEM
   or scratch. Include startup stores to initialize required data.
   Watch 16 for running and 17 for boot_error. After error resend the
   entire frame from sync. After success reset to reload. There is no
   loader ACK on TX.

## Owner decisions before freeze

* Confirm pads, jumper availability, clock rate and management UART
  divider. Keep the map DRAFT until approved for ecosystem reporting.
* Decide when to integrate H2T/DFT. Confirm the WB register map, FIFO
  sizes. Boot needs no strap (ADR-0036: UART at reset, WB by software).
* Confirm shuttle power defaults, SRAM views, timing corners and PDN
  hooks. Run the management sender and powered harness tests before
  accepting the interface.
