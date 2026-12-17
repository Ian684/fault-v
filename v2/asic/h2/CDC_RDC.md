# H2 CDC / RDC argument (PRESILICON P1, 2026-12-17)

Scope: the H2 ASIC top `rtl/v1_zmmul_p/fault_v_asic_top.sv` and everything below it (as in `asic/h2/sources.txt`). Method:
reading the RTL plus a search for every edge-sensitive process. This is a written argument, not a structural CDC tool run.
No CDC tool is installed here.

## Clocks
- **One clock.** Every `always_ff` in rtl/v1_zmmul_p, rtl/soc, rtl/state, rtl/feed and rtl/bounds is `@(posedge clk)`.
  The only other edge is `negedge reset_n` in the reset synchronizer (below). Both SRAM ports of every macro use the same
  `clk` (`fv2_mem.sv` clk0/clk1, `fault_v_memory.sv` clk0/clk1). No clock gating, no generated or divided clocks: the UART
  bit timing is a counter enable (`CLKS_PER_BIT`), not a clock.
- Therefore there is no clock-domain crossing inside the core.

## Asynchronous inputs (all synchronized before use)
| Input | Synchronizer | SDC |
|---|---|---|
| `uart_rx` | 2 flops in `fault_v_uart_rx` (`rx_meta` -> `rx_sync`), reset to idle 1; the loader's only path from the pin | false path to the first sampling flop's D only (`gen_signoff_sdc.py`) |
| `gpio_in[1:0]` | 2 flops in the top (`gpio_meta` -> `gpio_sync`), the SoC sees only `gpio_sync` | same |
| `reset_n` | 3-flop synchronizer `reset_pipe`: asynchronous assert (`negedge reset_n` sets all to 1), synchronous release (shifts in 0) | false path ends only at the SET_B pins of those 3 flops |

Each data input is a single bit with its own synchronizer, so there is no multi-bit reconvergence. `gpio_in[1:0]` are two
independent bits; software reads them as a pair, so a one-cycle skew between them is possible and harmless.

## Resets
- **One reset domain.** `system_reset = reset_pipe[2]` is synchronous to `clk`. The core reset is `core_reset = system_reset ||
  !running`, also synchronous (`running` is a flop of the loader). All other flops reset synchronously from these.
- Reset release is synchronous, so there are no recovery/removal paths except the 3 synchronizer flops. Their release is
  timed by STA as ordinary flop-to-flop paths after the first stage.
- SRAM macros have no reset; the loader fills IMEM/DMEM and software initialises the rest. In GLS the SRAM model starts at X.
  The E45 GLS preloaded all banks, so X starts are not exercised there; the SDF GLS (Codex task) reports X on outputs.

## What changes later
- The Caravel harness (P5, on H2T) adds the wishbone clock and the harness reset. The analysis must be redone there.
- H2T keeps the single core clock (h2t_arch). CLINT `mtime` counts `clk` cycles, so it adds no domain.
