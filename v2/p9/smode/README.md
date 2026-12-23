# S-mode and Sv32 virtual memory for H2T (P9, ADR-0041)

A copy of the H2T SoC with supervisor mode, trap delegation and paged virtual memory: what an operating system with separate processes needs.
Off after reset; then the core behaves as H2T in every cycle. The finished H2T does not change. Evidence class SIM; area and timing SYNTH,
before placement. Not built for an FPGA.

## Result

All 53 S-mode and Sv32 tests of riscv-arch-test that apply give the results of the reference simulator Spike, and 2,000 random programs with
page tables agree with an independent model in every retirement, trap and value.

| Cost (core alone, sky130, TT, before placement) | H2T | With S-mode and Sv32 |
|---|---|---|
| Cell area (µm²) | 367,187 | 409,628 (+11.6 %) |
| Flops | 3,238 | 3,996 |
| Setup slack at 40 ns (ns) | 26.61 | 25.02 |

## What it implements

RISC-V Privileged Architecture 1.12, RV32.

- S-mode with its CSRs, `medeleg`, `mideleg`, `sret`, `scounteren`, `TVM`, `TW`, `TSR`, supervisor software, timer and external interrupts.
- Sv32: pages of 4 KB and 4 MB, two-level walk in hardware (`h2t_mmu.sv`), `SUM`, `MXR`, `MPRV`, three kinds of page faults, `sfence.vma`.
- A TLB of 8 entries for instructions and data together (parameter; 2 and 16 are tested too).
- Physical memory protection also applies to translated addresses and to the reads of the page tables.
- **On:** CSR 0x7C1 bit 1. With the bit clear, S-mode and all new CSRs do not exist, as in H2T.

Choices where the specification leaves room: a page with `A` clear, or a store to one with `D` clear, gives a page fault (Svade), the hardware does
not write page tables; no ASID (`satp.ASID` is always 0) and the `G` bit has no effect, so `sfence.vma` clears more than it must; page tables
have to be in the data memories (0x1xxxxxxx), elsewhere the walk gives an access fault.

## Checks

| Check | Result |
|---|---|
| Random programs against the Python model `cosim/model.py`, written from the specification | 2,000 programs, 19,061,805 events, 0 differences; every cause from every mode, both page sizes and all access kinds seen |
| The model itself, on unchanged H2T | 400 programs, 916,104 events, 0 differences |
| riscv-arch-test, commit 4e220367, against Spike | 53 of 53 tests, 4,664 result words. In two tests 12 words differ in `satp.ASID` only: Spike has an ASID, this core has none, which the specification allows |
| 16 directed cases with expected results written by hand (permissions, megapages, table errors, delegation, two processes, ...) | all pass |
| Feature off, against H2T, cycle by cycle | 600 programs, 1,212,336 trace lines, identical |
| 16 H2T test suites on this core with the feature off | all as on H2T |
| 40 broken copies of the RTL | all found |
| TLB of 2 and of 16 entries | same tests pass |

Not covered: a real operating system (32 KB of data memory is too little for Linux), SoC-level tests with paging on, layout, FPGA. Software
that uses it needs a new target contract.

## Files

`rtl/`: `h2t_mmu.sv` and the H2T files that change. `programs.py`, `directed.py`, `mutants.txt`: tests for the shared bench in `cosim/`. `arch/`:
the riscv-arch-test runner; the tests are not copied here, `link.ld` follows the one of that project (BSD-3-Clause). `run.py`: receipt; it
calls `all.sh` (7 minutes) and needs `regress.py smode` (20 minutes) first. Result: `evidence/runs/p9_smode_20261223T185618Z_b2826d/results.json`.
