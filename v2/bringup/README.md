# H2C first-silicon kit

Start with the [bench sequence and stop conditions](BRINGUP_PLAN.md). The Caravel
[map](../asic/h2c/pinmap.md) is approved (ADR-0039). This directory supplies host utilities and
small IMEM images and [management firmware](mgmt/main.c) (compiled and linked against
the Caravel firmware, see below; never run on a chip).
No board access is assumed.

## Offline use

From `v2/bringup`, use a Python 3 interpreter (`python` below). Help, frame
generation, decoding and the fake sweep use only the standard library.

```text
python host/fv_boot.py --self-test
python host/fv_boot.py images/k.hex --bad-crc --dry-run rejected.frame
python host/fv_boot.py images/echo.hex --dry-run echo.frame
python host/fv_la_decode.py 00000000_00000014_00001204
python host/fv_la_decode.py 8000000b_00000000_00000014_00000000
python host/fv_shmoo.py --self-test
python host/fv_shmoo.py --demo synthetic.csv
```

Output files must be new. Boot accepts raw little-endian .bin or ASCII .hex
with whitespace-separated eight-digit instruction words or two-digit bytes
in wire order. Use one width throughout, no addresses, comments or Intel HEX.
Supply a payload, never a framed capture. No padding is added by the host.
The K test checks both packets from [h2c_boot.py](../asic/h2c/tests/h2c_boot/h2c_boot.py).
The echo payload follows [run_echo.py](../asic/h2c/tests/run_echo.py).

LA takes hex including leading zeros, high word first, optional 0x and underscores.
The first example decodes EBREAK at PC 0x14. The second illustrates a machine
external interrupt. The upper word is optional. Zero alone cannot establish
whether a trap occurred.

## Wishbone from management flash

From `v2/bringup` run the offline checker and generate one header for the
Caravel management build. Use a new output path for each conversion.

```text
python -B mgmt/check_wb.py
python -B mgmt/hex2c.py mgmt/stream.hex mgmt/image.h
python -B mgmt/hex2c.py images/k.hex k_image.h
```

Build [main.c](mgmt/main.c) with your selected header named `image.h`.
The generator uses the UART utility's payload parser, emitting little-endian
words without framing. Only [stream.hex](mgmt/stream.hex) matches the
[WB regression](../asic/h2c/tests/run_wb.py) increment program. It enables
DMEM initialization and the 64-word test. Keep it out of UART trials because
it needs a preloaded increment. The six images in `images/` skip that test.
In particular, echo.hex expects UART bytes. WB boot of echo.hex is untested.

Capture TX and GPIO from before release. Inspect management RAM symbols
`observed_id`, `last_status`, `received`, `la` (low word first) and `result`.
Result 0 means pending, 1 means the management sequence completed, 2–8
identify boot failures and 10–15 stream failures. For non-stream images
completion only indicates release. Check the image signature separately.
The immediate LA sample can precede halt or tear. Repeat reads after halt
or park until stable, then pass words 3,2,1,0 to fv_la_decode.py.

The Python model reads C address constants and the [WB table](../asic/h2c/wishbone.md)
and replays the successful sequence with immediate stream service. It does
not execute C, model timing or test the wrapper. See the [plan](BRINGUP_PLAN.md)
for the separate RTL receipts and negative controls.

**Checked 2026-12-19 (ADR-0036)** against efabless/caravel_mgmt_soc_litex `verilog/dv/firmware/APIs/`
(firmware_apis.h, la.h, gpios.h, mgmt_gpio.h, user_space.h, uart_api.h) and the caravel_user_project cocotb test
hello_world_uart.c, which includes `<firmware_apis.h>`:

* Function names and spellings in main.c exist as used. `firmware_apis.h` is a wrapper that includes defs.h,
  gpios.h, la.h, mgmt_gpio.h, uart_api.h and user_space.h.
* LA: `LogicAnalyzer_read` returns `reg_laN_data_in` and touches no enable; `inputEnable` writes `reg_laN_iena`
  directly (1 = sample); `outputEnable` writes `reg_laN_oenb = ~mask` (all ones passed = all outputs on). main.c
  therefore passes 0 to outputEnable (firmware drives no probe) and all ones to inputEnable.
* User Wishbone base: `USER_SPACE_ADDR 0x30000000`, the same base main.c uses; `User_enableIF()` sets
  `reg_wb_enable = 1`.
* Compiled and linked 2026-12-19 (`mgmt/build_caravel.sh`, run `v2/evidence/runs/mgmt_caravel_cc_*`, SIM): main.c
  builds with -Wall -Wextra -Werror against caravel_mgmt_soc_litex 503eda0 (vexriscv crt0, sections.lds) for the
  stream and K images; 2.2 KB flash, 288 B of the 1 KB RAM, reproducible hashes. GPIO mode values come from the
  caravel.h enum (pull-up 0x0800, pull-down 0x0c00; the defs.h comments have them swapped).
* Still to do on hardware only: linker placement, flash and RAM capacity on the shuttle's management SoC, external
  watchdog, clock/reset timing and RX idle through ownership transfer, debugger access. Compile against the
  shuttle's firmware tree and run the powered harness tests before board use.

## Owner-controlled work

**Every board session**, including FPGA rehearsal, requires separate owner
approval, a new SSH key and the owner installing the runner on the board
(ecosystem `packages/fault-sdk/v2_board_run.py`). The owner supplies the board,
confirmed wiring, approved electrical envelope and sequence, management flash
image, serial adapter, calibrated instruments and interlocks. Keep FPGA and
silicon records separate.

Only live send requires pyserial. After the plan's reset and mux checks, use
`python host/fv_boot.py images/k.hex --port PORT --baud BAUD` with the approved
port and verified integer baud. Add `--bad-crc` for the first negative test.
The tool writes and drains TX only. Use an independent capture on pad 9, including
during port close. Leave modem control lines disconnected from reset. Use a
binary terminal on the same adapter after echo boot for the two challenge bytes.

The shmoo CLI only demonstrates synthetic data. For an approved run, call
the Python API from `host/` with an owner-provided bench adapter.

```python
from fv_shmoo import sweep, render

def run_grid(bench, approved_hz, approved_mv, path):
    with open(path, "x", encoding="utf-8", newline="") as out:
        results = sweep(approved_hz, approved_mv, out,
                        hold_reset=bench.hold_reset, voltage=bench.set_voltage,
                        clock=bench.set_frequency, check=bench.check,
                        shutdown=bench.shutdown)
    print(render(results))
    return results
```

Validate the complete grid and transitions against the approved limits before
calling. Each point starts with reset asserted. Setters must enforce interlocks,
settle and verify actual mV and Hz. `check(hz, mv)` restores management setup,
boots and runs the plan's bounded checks, returning True or False. Raise on
instrument, safety or setup faults. The driver flushes requested settings and
verdict per point, aborts on exceptions and calls shutdown on exit from the loop.
Shutdown must tolerate partial setup. Log actual readings and captures separately.
The PSU and clock defaults raise NotImplementedError. Demo axes are arbitrary.

Untested here are live serial I/O, management firmware execution, handoff, LA capture,
physical reset, instruments, scan and board operation. Full ISA, trap and model
replay firmware must be prepared for the approved target. The smoke images
exercise individual paths. No silicon limits or sign-off follow from host tests.

The [receipt key](BRINGUP_PLAN.md#receipt-key-and-management-map) covers
UART images, UART echo and WB core-top SIM. Silicon behaviour remains unmeasured.
