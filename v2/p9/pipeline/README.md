# Pipelined CPU core for H2T (P9, ADR-0041)

A second CPU for the H2T SoC with the same ports, instructions, CSRs and memory protection: fetch queue, decode, execute, memory and commit,
in order, at most one instruction per cycle. The finished H2T does not change. Evidence class SIM and BMC; area and timing SYNTH, before
placement. No bitstream.

## Result

Programs that run on the CPU alone need about a third of the cycles, with the same instructions executed. Where the CNN engine does most of
the work, a hop is 9 to 23 % shorter.

| G10 firmware on the CPU alone | H2T, cycles | Pipelined, cycles | Faster | Cycles per instruction |
|---|---|---|---|---|
| Plain model, every window from the start (3 windows) | 123,901,933 | 33,977,078 | 3.65 × | 6.68 → 1.83 |
| Plain model, streaming | 57,476,627 | 15,565,189 | 3.69 × | 6.63 → 1.80 |
| B1 kernels, every window from the start (16 windows, flat head) | 32,550,280 | 10,846,373 | 3.00 × | 7.57 → 2.52 |
| B1 kernels, streaming (16 windows, flat head) | 7,104,913 | 2,372,512 | 2.99 × | 7.59 → 2.54 |

| G10 configuration with the engine, cycles from the hop to the class (median) | H2T | Pipelined | Change |
|---|---|---|---|
| B6 | 149,463 | 115,024 | -23.0 % |
| B7 | 19,562 | 16,284 | -16.8 % |
| B8 | 149,711 | 115,604 | -22.8 % |
| B9 | 17,479 | 15,951 | -8.7 % |
| B10 | 17,130 | 15,293 | -10.7 % |

| Cost of the core alone (sky130, TT) | H2T | Pipelined |
|---|---|---|
| Cell area at 40 ns (µm²) | 364,568 | 381,807 (+4.7 %) |
| Cell area at 12 ns (µm²) | 370,871 | 387,572 (+4.5 %) |
| Flops | 3,238 | 3,402 |
| Longest path at the 8 ns target (ns) | 6.49 | 7.07 |
| On the FPGA, out of context: clock at which it would fit | 63.5 MHz | 59.0 MHz |

So the clock would be 7 to 8 % lower. The areas of H2T differ a little from those of the other P9 items: ABC crashes on this core with the first
steps used there, so both cores are built here with `strash; dch -f`.

## How it works

- **D** decodes and reads the registers, **X** computes, **M** accesses the data memory and is the only place where a normal instruction
  commits. Every exception found in X or M is raised in M, so exceptions are precise.
- Results go from X and M straight to D. A load and the instruction that needs it: the wait is the memory access.
- `jal` and backward branches are followed in D, other jumps are known in X. There is no predictor memory.
- CSR instructions, `mret`, `wfi`, `ecall`, `ebreak`, illegal instructions, fetch faults and interrupts wait until X and M are empty and are
  done alone in D. So CSR state never changes while another instruction is under way.
- The instruction memory accepts a request in every cycle (`h2t_imem.sv`, same SRAM macros and boot port). The fetch unit asks for up to 4
  words ahead and drops the answers of an abandoned path.
- CSR file, decoder, ALU, multiplier, divider, custom unit, register file and PMP checker are the unchanged H2T files.

## Checks

| Check | Result |
|---|---|
| Random programs against the Python model `cosim/model.py`, written from the specification | 3,000 programs, 7,856,934 events, 0 differences |
| The model itself, on unchanged H2T | 400 programs, 915,305 events, 0 differences |
| riscv-formal, instructions, bounded to 32 cycles from reset; multiply and divide replaced as for H2T | 48 of 48 pass |
| riscv-formal, CSRs, traps and program counter | 33 of 33 pass |
| riscv-formal on 6 broken copies | all found |
| H2T suites `isa`, `arch`, `arch_split` | all as on H2T |
| The other 13 H2T suites | 10 pass; 3 fail only where they expect H2T's cycle numbers, see below |
| G10 firmware on the CPU alone, 8 programs | same outputs, same number of instructions |
| G10 configurations B6 to B10 | same classes and jobs |
| 35 broken copies of the RTL | all found |
| Fetch queue of 8 words | same tests pass |

Two of the 81 riscv-formal checks do not finish as they are in the 1,200 s that the others get, because this core runs many more instructions
than H2T in the same 32 cycles. `reg_ch0` is the same model, solved with CaDiCaL instead of ABC's own solver (`formal/hard.sh`). `pc_fwd_ch0`
gets four helper assertions, proved in every cycle together with the check (`formal/prepare.py`, mode `pc`). Broken copies are found both ways.

Three H2T suites cannot pass here, because they expect the cycle numbers of H2T: `core` (custom unit and CNN run latency, 2 of 11 tests), `core3`
(division latency, 1 of 11) and `legacy` (a table of cycle counts). In that table only cycle columns differ, and the instruction counts of
programs that poll for the DMA or the accelerator. `soc` and `cert` are compared without their cycle column.

The first pass of the riscv-formal instruction checks was disturbed: `formal/run.sh` was edited while it ran, so its last line ran twice and
overwrote the result list and four logs. The list was rebuilt from the logs of the single checks; the four were run again on the same netlist.

One of 36 broken copies, `custom_result_early`, was taken off the list: the core then only runs a custom instruction again and gets the same
result later, so results cannot differ (0 of 1,500 programs).

The receipt before the last one (`p9_pipeline_20261223T212640Z_a1147d`) says FAIL: Verilator crashed while it built one broken copy. It is kept;
`mutants.py` now builds a second time before it gives up.

Not covered: gate level, layout, a board. Instruction timing differs from H2T, so software that counts cycles sees other numbers; that needs a
new target contract.

## Files

`rtl/`: `fault_v_cpu.sv`, `h2t_fetch.sv`, `h2t_imem.sv`, and `fv2_soc.sv` with the other instruction memory. `programs.py`, `mutants.txt`:
tests for the shared bench in `cosim/`. `formal/`: riscv-formal. `g10.py`: G10 configurations on both cores. `run.py`: receipt.
Result: `evidence/runs/p9_pipeline_20261223T213352Z_ef0724/results.json`.
