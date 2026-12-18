# H2C first-silicon kit

Start with the [bench sequence and stop conditions](BRINGUP_PLAN.md). The Caravel
[map](../asic/h2c/pinmap.md) is DRAFT. This directory supplies host utilities and
small IMEM images. No board access is assumed.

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

Untested here are serial I/O, firmware execution, management handoff, LA capture,
physical reset, instruments, scan and board operation. Full ISA, trap and model
replay firmware must be prepared for the approved target. The smoke images
exercise individual paths. No silicon limits or sign-off follow from host tests.

RTL check (2026-12-18, Claude): every image in `images/` was booted through `fv_boot.py`'s framing on the H2C core
top (`v2/asic/h2c/tests/run_images.py`, xsim) and matched the expectations in BRINGUP_PLAN steps 5–8: 10/10 cases
(K, bad CRC, echo 5A→5B/C3→C4, GPIO 0/5/A/F, DIV, DOT4, EPOCH). Receipt `evidence/runs/p5_h2c_images_20261218T084341Z_540c60`.
Evidence class SIM; silicon behaviour is still unmeasured.
