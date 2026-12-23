# ADR-0041: optional extensions (P9), scope and pass criteria

- **Date:** 2026-12-23. **Status:** accepted; the owner asked for all seven items in chat ("全做").
- **Written before the work.** A criterion is not changed after its result is known. An item that misses its criterion is
  kept and reported as a negative result.

## Rules for all items

1. Everything lives in `v2/p9/<item>/`. `v2/rtl/`, `v2/runtime/fw2/`, the manifests, H2, H2T, H2C (ADR-0039) and the
   release `v2.0.0` do not change. A variant copies the H2T file that it changes and takes the others from `v2/rtl/`.
2. A variant with its new feature unused must retire the same instructions with the same results as H2T on the H2T
   regression programs.
3. Every check has a negative control: a deliberately broken version that the check must catch.
4. Evidence classes stay separate: simulation is SIM, a formal proof is formal, yosys results are SYNTH, gate power is
   ASIC_ESTIMATED. None of the items is laid out. Nothing here is measured on the board without a session that the owner
   approves.
5. The S-mode, CLIC and debug variants change the contract. The ecosystem is told before any of them enters an FPGA build
   that it could use.

## Items and pass criteria

| Item | Folder | Passes when |
|---|---|---|
| FreeRTOS | `freertos` | Kernel V11.3.3 with its unmodified RISC-V port runs on the unmodified H2T RTL: preemption, queue, mutex with priority inheritance, software timer, stack check, a PLIC interrupt that wakes a task. Two register-check tasks find no corrupted register over at least 1,000 ticks. Controls: a port that loses one register, and a tick that is too slow, are both caught |
| Clock gating | `clockgate` | The gated netlist is equivalent to the ungated one (sequential, on the gated blocks), gate-level simulation gives the same outputs, clock-gating checks have no violation at TT, and power with the same activity is lower. The saving is reported whatever its size |
| LBIST and compression | `lbist` | The signature is the same in repeated good runs, and injected faults change it. Coverage of LBIST and of compressed patterns is reported next to the plain scan coverage of H2D (99.35 %). Compression passes when it loses at most 1 point of coverage at a data volume at least 5 times smaller |
| CLIC | `clic` | Level and priority preemption in hardware, vectored entry, `mnxti` and tail chaining behave as the reference model says on directed and random tests. The latency is measured against the software nesting of H2T. With CLIC mode off, rule 2 holds |
| Debug module | `debug` | An unmodified OpenOCD and GDB halt, resume, single-step, read and write registers and memory, load a program and use breakpoints on the simulated chip over JTAG. A halt request in every CPU state leads to a precise halt |
| S-mode and Sv32 | `smode` | Delegation, `sret`, `satp`, TLB, page-table walk, page faults, `sfence.vma`, SUM, MXR, A/D handling agree with an independent Python model on directed and random tests, and the S-mode and Sv32 tests of riscv-arch-test that apply pass |
| Pipelined core | `pipeline` | Same ISA results as the H2T core on the ISA random tests, the arch suites and riscv-formal. Cycles on the G10 workloads and synthesis area and delay are reported against H2T, faster or not |

## Versions used

FreeRTOS-KernelV11.3.3.zip (`dd728be9…`, equals the digest of the GitHub release), xpack-openocd-0.12.0-7 (equals its
published `.sha`), gdb-multiarch 15.1-1ubuntu1~24.04.1 (`40d05794…`, equals the Ubuntu package index). The owner approved
the three downloads. They are outside git; FreeRTOS is under the MIT licence.
