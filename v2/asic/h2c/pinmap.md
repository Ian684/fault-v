# H2C interface

**Approved by the owner on 2026-12-23** and built into the signed wrapper ws3 ([ADR-0039](../../docs/research/ADR/ADR-0039-h2c-final.md)).
A change needs a new approval and a new wrapper sign-off. `check_pinmap.py` compares the table with the RTL and the pad modes.

[CSV](pinmap.csv) lists every pad from the wrapper's perspective.
OEB 1 disables the user driver. All are 1 during reset and until the
fourth rising edge after release. Management pad mux settings still apply.

| mprj_io | Function in ascending order | Direction | Active OEB |
|---|---|---|---|
| 0–4 | fixed management startup, SPI/debug | ignored input | 1 |
| 5–7 | management reserved, 6 optional management TX | ignored input | 1 |
| 8 | uart_rx, pull up | in | 1 |
| 9 | uart_tx | out | 0 |
| 10–11 | gpio_in[0], gpio_in[1], pull down | in | 1 |
| 12–15 | gpio_out[0] through gpio_out[3] | out | 0 |
| 16 | running | out | 0 |
| 17 | boot_error | out | 0 |
| 18–37 | spare | ignored input | 1 |

ChipFoundry verilog/rtl/user_defines.v fixes 0–4 for SPI/debug at power-on.
The other pads start in the modes of [user_defines.v](wrapper/user_defines.v):
outputs (9, 12–17) in user output mode, inputs in management input modes
with their pull (8 up, 10–11 and spares down, 5–7 none). A pull does not
work in user mode: there the pad output enable is the wrapper's OEB, which
is 1 for an input and leaves the pull off. The wrapper reads io_in in both
modes, so UART boot needs no management firmware to set up pad 8.
Leave JTAG, flash and housekeeping access alone. All H2 signals fit below
the template's 19-pad split. No clock, reset or mode strap consumes a pad.
Use wb_clk_i continuously and active-high wb_rst_i inverted to reset_n.
This shares the management clock without a clock mux or a second reset
domain. See [CDC](cdc.md). Reset selects UART. Management can select
[Wishbone boot](wishbone.md) without a jumper or extra pad. Pad 16
reflects the selected source's release and pad 17 is low in WB mode.

## Logic analyzer

| la_data_out | Source |
|---|---|
| 31:0 | debug_status |
| 63:32 | fault_pc |
| 95:64 | fault_addr |
| 127:96 | `trap_cause` (H2T mcause of the last trap; bit 31 = interrupt) |

The wrapper clamps all LA outputs to zero until release. It ignores
la_data_in and la_oenb entirely. No LA bit can release reset, inject
a clock or start boot. Set management output enables inactive
(la_oenb all ones) and enable management input sampling before reading.
Read after halt with stable status. Three separate reads are not atomic.
RTL clamps require powered logic. Verify harness isolation with vccd1 off
before enabling management reads. Analog pins are untouched, IRQ is zero.
