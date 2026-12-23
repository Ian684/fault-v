# Debug support for H2T: JTAG, debug module, OpenOCD and GDB (P9, ADR-0041)

A copy of the H2T SoC that an unmodified OpenOCD and GDB can stop, inspect and load over JTAG. Without a debugger it behaves as H2T in
every cycle. The finished H2T does not change. Evidence class SIM; area and timing SYNTH, before placement. Not built for an FPGA.

## Result

OpenOCD 0.12.0 and GDB 15.1, both as downloaded, complete a session of 72 checks with the simulated chip: load a C program, breakpoints in
software and hardware, watchpoints, single steps, call stack, reading and changing variables, registers and CSRs, Ctrl-C, reset. The same at
three JTAG speeds.

| Cost (sky130, TT, before placement) | Cell area (µm²) | Flops | Setup slack at 40 ns (ns) |
|---|---|---|---|
| H2T core | 367,187 | 3,238 | 26.61 |
| Core with debug mode | 381,615 (+3.9 %) | 3,390 | 26.72 |
| Debug module | 17,113 | 279 | 35.89 |
| JTAG port | 6,953 | 148 | 38.67 |

All together 10.5 % of the H2T core.

## What it implements

RISC-V External Debug Support 0.13.2, one hart.

- JTAG port (`debug_dtm.sv`): 5-bit instruction register, IDCODE `0x1fa57001`, `dtmcs`, `dmi`. TCK is sampled with the system clock.
- Debug module (`debug_dm.sv`): halt, resume, halt on reset, reset of everything but itself; abstract access to the 32 registers; a program
  buffer of 4 words with automatic repetition; system bus access of 8, 16 and 32 bits to all memories and devices, also while the core runs.
- Hart (`debug_core.sv`): debug mode, `dcsr`, `dpc`, `dscratch0`, single step with or without interrupts, `ebreak` into debug mode, and two
  triggers for an instruction, load or store address (type 2, equal, before the instruction).
- A halt is precise: it waits for the end of the instruction under way. `wfi` ends at once. The HALTED state of H2T, where a program ends,
  can be entered too, so the debugger can look at a finished program.
- **JTAG pins:** only with the macro `FV_JTAG`. Without it the ports are those of H2T and JTAG stays in reset.

Limits: a load or store of the core cannot reach the instruction memory, so programs are loaded through the system bus
(`riscv set_mem_access sysbus progbuf` in `gdb/openocd.cfg`). In M-mode with `HALT_ON_TRAP` set after reset, an exception still halts
the core as on H2T.

## Checks

| Check | Result |
|---|---|
| Session with GDB through OpenOCD | 72 of 72 checks at 1, 2 and 5 clock cycles per half period of TCK |
| Random debugger against the Python model: halts at random times, steps, triggers, register and bus accesses, changes of registers | 48 runs, 24,000 operations, 59,834 halts, 17,349,948 events, 0 errors |
| Halt request in every state of the CPU | all 21 states of a running core hit, every halt precise; the HALTED state in a directed test |
| 21 directed tests (JTAG registers, too fast requests, command errors, halt on reset, `mprv`, triggers, ...) | all pass |
| No debugger, against H2T, cycle by cycle | 600 programs, 1,212,336 trace lines, identical |
| 16 H2T test suites on this core | all as on H2T |
| 31 broken copies of the RTL | all found |

Two receipt runs stopped early and wrote nothing: three OpenOCD processes used the same telnet port, and the script expected 90 checks of a
session that has 72. Both were faults of the test scripts; the RTL did not change.

Not covered: a real JTAG cable, layout, FPGA. A chip or bitstream with this port needs a new target contract. The debug port has no lock:
who has the pins controls the chip.

## Files

`rtl/`: the three new modules and the four H2T files that change. `bench/`: a simulated chip driven through its JTAG pins (`directed`, `halts`,
`serve` for OpenOCD). `gdb/`: the session with GDB. `run.py`: receipt; it calls `all.sh` and needs `regress.py debug` (20 minutes) first.
Result: `evidence/runs/p9_debug_20261223T184945Z_6560a9/results.json`.
