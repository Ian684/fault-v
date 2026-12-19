# ADR-0036: H2C boot select (software, UART default) and management firmware API names

Date: 2026-12-19. Status: **DECIDED** by Claude on the owner's delegation ("H2C 開機方式你決定", "都你決定",
2026-12-19). This is a decision record for the draft interface, not a freeze: the pin map stays DRAFT until the
P5 freeze.

## 1. Boot select: software, UART at reset, no strap pad

Question (from Codex, 2026-12-18): a physical boot-mode pin, or the software select already in the Wishbone bridge.

Decision: keep the software select of `v2/asic/h2c/wishbone.md`. Hardware reset selects UART (CTRL = 0);
management firmware selects Wishbone boot with CTRL = 1 and releases the core with CTRL = 3. No boot-mode pad.

Reasons:
- No pad is spent and no RTL or netlist changes: the running H2C route (h2c_c4j) stays valid.
- Both paths already pass SIM: WB boot `run_wb` 10/10 and UART boot `run_echo` (RTL and zero-delay gate level).
- The bring-up board needs no jumper for WB boot. UART boot stays available as the fallback when the management
  core or its flash is not working, which is what a strap would otherwise be for.

Known risk and mitigation: a UART frame on pad 8 can start the core before management claims ownership
(wishbone.md "Boot and restart"). A start needs the 4-byte sync 46 56 01 00, a word count, the payload and a
matching CRC-32, so noise is very unlikely to do it. The board keeps a pull-up on pad 8 and no host connected during
WB bring-up, and management firmware writes CTRL = 1 before anything else. If the shuttle review asks for a
hard guarantee, the fallback is a strap read at reset; that would be a new RTL change and a new route.

## 2. Management firmware names: the Caravel firmware C API

Question: which names the management C code uses (draft `v2/bringup/mgmt/main.c`, `v2/asic/h2c/tests/h2c_boot/`).

Decision: use the Caravel firmware C API as documented at
caravel-sim-infrastructure.readthedocs.io/en/latest/C_api.html (read 2026-12-19). Checked there, with these exact
names: `ManagmentGpio_write(bool)`, `ManagmentGpio_outputEnable()` (the API's own spelling), `GPIOs_configure(int,
enum gpio_mode)`, `GPIOs_loadConfigs()`, `GPIO_MODE_USER_STD_INPUT_PULLUP`, `GPIO_MODE_USER_STD_OUTPUT`,
`GPIO_MODE_USER_STD_INPUT_PULLDOWN`, `User_enableIF()`, `LogicAnalyzer_read(enum la_reg_number)`,
`LogicAnalyzer_inputEnable(reg, mask)` (high enables user -> firmware), `LogicAnalyzer_outputEnable(reg, mask)`
(low enables firmware -> user), `LA_REG_0..3`.

- main.c no longer uses raw `reg_la*` registers (not named in that API); it calls `LogicAnalyzer_*`.
- The Wishbone bridge is still accessed by address (0x3000_0000, the user area of the ChipFoundry
  caravel_user_project template) through `REG()`, so `check_wb.py` keeps checking every access against
  wishbone.md. The API's `USER_readWord/USER_writeWord` take a word offset (address / 4) and are an equivalent
  alternative.
- Still open, for the first compile against the shuttle's firmware tree: the header name `firmware_apis.h` (the
  page names no header), and one API note that says `LogicAnalyzer_read` needs the probe "configured as output",
  which disagrees with the inputEnable text: check on the powered harness test before trusting LA reads.

## 3. P7 package and board facts checked the same day

`v2/board/PACKAGE.md` now carries the Caravel WLCSP 6 x 10 ball for every row (caravel-harness docs, pinout.html
Table 1), and `v2/board/BOARD_SPEC.md` the documented supply, clock, GPIO and reset values. Not found: a QFN-64
mapping, sequencing, ramp, inrush, clock duty/jitter/levels and reset pulse width; they stay TO VERIFY. One
inconsistency in the source (ground on D6 vs D7) is noted in PACKAGE.md; the grid was used.

## Consequences

- No RTL, netlist, route or pinned path changes.
- Reportable to the ecosystem as a fixed H2C bring-up interface decision (boot: UART at reset, WB by software;
  management API names), with the pin map itself still DRAFT.

## Update 2026-12-19 (later the same day): source read, one fix

Read the API source (efabless/caravel_mgmt_soc_litex `verilog/dv/firmware/APIs/`): `firmware_apis.h` is the
wrapper header; `USER_SPACE_ADDR` is 0x30000000; `LogicAnalyzer_read` returns `reg_laN_data_in` and needs no
enable write; `LogicAnalyzer_outputEnable(reg, mask)` stores `~mask` into `reg_laN_oenb`. The first edit of main.c
passed all ones, which would have enabled every firmware LA output; it now passes 0 (oenb all ones, as in the
original draft). The "probe should be configured as output" note in the docs does not match the code and is not
relied on. Header-name and LA questions of section 2 are closed. P7: QFN-64 pin map (efabless breakout symbol),
reference-board power/clock/reset/flash practice and every BOM part checked; W25Q32JVSSIQ (Winbond: not
recommended for new design) replaced by the pin-compatible W25Q32RVCSJM; KiCad 10 ERC 0 errors 0 warnings.
What remains needs the physical chip or board (bench items in BOARD_SPEC.md / PACKAGE.md).

Compile check (same day, owner approved the download): main.c compiles with -Wall -Wextra -Werror and links with the
upstream vexriscv startup and linker script (caravel_mgmt_soc_litex 503eda0, GCC 13.2), for both images; evidence
run `mgmt_caravel_cc_20261219T144055Z_00a97d7`. Not executed on a CPU model.
