# P9: seven optional extensions of Fault-V 2.0

Each is a separate version with its own folder, tests and receipt. H2, H2T, H2C and the release `v2.0.0` do not change. Rules and pass
criteria were written before the work: [ADR-0041](../docs/research/ADR/ADR-0041-p9-extensions.md). All seven pass. No layout, no board run.

| Item | Result | Evidence class |
|---|---|---|
| [FreeRTOS](freertos/README.md) | Unmodified kernel V11.3.3 on the unmodified H2T: tasks, queue, mutex, timer, interrupt from the PLIC | SIM |
| [Clock gating](clockgate/README.md) | H2C core with gated clocks, proved equal: 23 % less power | SYNTH, before placement |
| [LBIST and scan compression](lbist/README.md) | Self test finds 97.50 % of the stuck-at faults in 0.33 s; compressed patterns 24.3 times smaller | SYNTH and SIM |
| [CLIC](clic/README.md) | Interrupts with levels and vectors: 66.5 instead of 185.5 cycles to the handler's work | SIM and SYNTH |
| [Debug support](debug/README.md) | Unmodified OpenOCD and GDB over JTAG on the simulated chip | SIM and SYNTH |
| [S-mode and Sv32](smode/README.md) | Supervisor mode and virtual memory; 53 of 53 applicable riscv-arch-test tests | SIM and SYNTH |
| [Pipelined core](pipeline/README.md) | Three to nearly four times fewer cycles for programs on the CPU alone, 9 to 23 % fewer with the CNN engine; clock 7 to 8 % lower | SIM, BMC and SYNTH |

## On the FPGA of the PYNQ-Z2

Placed and routed out of context at 16 ns (62.5 MHz, the clock of H2T on the board), the same recipe for all (`fpga_ooc.py`, ROUTED-OOC). No
bitstream was made and nothing ran on a board.

| Version | LUT | Flip-flops | Setup slack (ns) | 62.5 MHz | Clock at which it would fit |
|---|---|---|---|---|---|
| H2T | 14,180 | 7,898 | +0.24 | yes | 63.5 MHz |
| CLIC | 14,921 | 8,030 | -6.27 | **no** | 44.9 MHz |
| Debug support | 14,858 | 8,459 | +0.26 | yes | 63.5 MHz |
| S-mode and Sv32 | 15,147 | 8,681 | -0.15 | **no** | 61.9 MHz |
| Pipelined core | 14,391 | 7,931 | -0.96 | **no** | 59.0 MHz |

All use 14 block RAMs and 25 DSPs. The last column is 1 / (16 ns - slack), an estimate from this one run.

- **CLIC:** the comparison of all interrupt priorities (five levels of comparators) goes straight into the trap logic. A register behind it would
  shorten the path and cost one cycle of latency. Not done.
- **Pipelined core:** the longest path goes from a result in M through the branch adder to the address of the instruction memory.

Receipt: `evidence/runs/p9_fpga_ooc_20261223T191244Z_c63332/results.json`.

## Shared files

`cosim/`: random programs, an instruction-level model written from the RISC-V specifications, and the simulator that compares every
instruction. `regress.py` and `on_variant.py`: the H2T test suites on a variant. `synth.sh`: cell area and timing. `common.py`: receipts.
