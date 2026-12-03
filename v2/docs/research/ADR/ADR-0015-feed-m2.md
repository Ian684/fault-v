# ADR-0015: Memory feed choice — M2 (dual-port, two streams per cycle) over M1 (single-port decoupled)

- **Date:** 2026-12-03
- **Status:** ACCEPTED (G2). Reversible; DUAL is a parameter.

**Evidence.** Both results use the same RTL `fv2_dot_engine`, the sky130 1rw1r SRAM behavioural models, and the same testbench cases. Both runs show 0 errors.

| Feed | cycles/group | Utilisation of 4 MAC/cycle | OOC xc7z020 @10 ns (LUT / FF / WNS) |
|---|---|---|---|
| A0 (Fault-V 1.0 accelerator, measured) | 7.01 | 14% | 1,015 / 435 / +0.52 ns (with job regs + validation) |
| M1 (single port, A then B) | 2.01–2.09 | 48–50% | 546 / 344 / +3.32 ns |
| **M2 (port0 = A, port1 = B)** | **1.01–1.02**; adverse 1.33–1.52 | **66–99%** | **540 / 311 / +3.62 ns** |

The speedup over A0 splits into two parts:
- Decoupling and pipelining: about 3.5×.
- Using the idle second read port of the 1rw1r macros: about 2×.

**Decision.** M2. It needs no more logic than M1, no extra macros, and no extra SRAM capacity, while delivering 2× the throughput. It therefore dominates M1 in the Pareto comparison.

**Known constraints** (layout rules for the compiler / buffer planner):
- Write-back must not share a bank with stream A (worst measured case 66%).
- Very short dot products (G = 1) are limited by the result queue (75%).
