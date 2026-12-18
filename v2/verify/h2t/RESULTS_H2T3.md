# H2T-3 results — PLIC, external interrupts, nesting, UART RX, GPIO change flags

Spec: [h2t_arch v0.3.4](../../spec/h2t_arch.md) §2, §5, §6.2, §6.3, §8. Decisions and deviations:
[ADR-0032, H2T-3 section](../../docs/research/ADR/ADR-0032-h2t1-core.md). RTL: `rtl/h2t/` only (H2 untouched).
Done by Claude, 2026-12-18. Evidence class SIM. Every receipt is under `v2/evidence/runs/`.

## What was built

| Item | Implementation |
|---|---|
| PLIC | `h2t_plic.sv`: 8 sources, priority 0-7, enable, threshold, claim/complete, level gateways, base 0x0C00_0000 |
| MEI | PLIC MEIP into the existing `mip.MEIP` input; priority MEI > MSI > MTI was already in `h2t_csr.sv` |
| Sources | 1 seq done_pending, 2 seq sticky error, 3 stream input available, 4 stream output ready (1), 5 UART TX idle, 6 UART RX valid, 7 GPIO change, 8 seq bus_err |
| UART RX | `h2t/fault_v_io.sv`: one-byte holding register, 0x2000_0108 read (no side effect) / write (pop), status bits 2-3 |
| GPIO change | 0x2000_0208 flags, W1C, 2-flop synchroniser, no flag in the first 3 cycles after reset |
| SoC | `uart_rx` port (default idle), PLIC as bus target 8, trap-mode pre-check for the new offsets |

## Results

| Check | Result | Receipt |
|---|---|---|
| H2T-3 directed (core3.py), 9 tests | 9/9 PASS | h2t3_core3_20261218T043245Z_033bab |
| core3 mutant (PLIC ties to the highest id) | test_prio FAILS as intended, others pass; RTL restored | h2t3_core3_20261218T043156Z_7cc768 (MUTANT.txt) |
| H2T-2 directed (core2.py), 15 tests | 15/15 PASS | h2t3_core2_20261218T043315Z_63e452 |
| H2T-1 directed (core.py), 11 tests | 11/11 PASS | h2t3_core_20261218T043339Z_7da06e |
| Divider unit (div.py), 200,000 random | 0 errors, max 17 cycles | h2t3_div_20261218T043421Z_496860 |
| PMP checker (pmp.py), 50,000 random | 0 mismatches | h2t3_pmp_20261218T043437Z_b1ac8b |
| H2T-0 directed (run.py directed) | h2t 6/6 PASS (h2 fails them) | h2t3_directed_20261218T043451Z_3d239d |
| C08 (run.py soc) | h2 = h2t = **258,532** cycles, 12/12 hops | h2t3_soc_20261218T043535Z_2a08c3 |
| B9 cert (run.py cert) | h2 = h2t = **668,298** cycles, 12/12 hops | h2t3_cert_20261218T043635Z_6adde8 |
| Legacy 1.0 suites (legacy.py) | PASS | h2t3_legacy_20261218T043746Z_aaac41 |
| Jobs (jobs.py) | PASS | h2t3_jobs_20261218T044406Z_08a573 |
| ISA (suites.py isa) | random differential PASS: 30 programs, 10,174 retired, 0 mismatches; rc = 1 only from the 5 frozen H2 directed cases (div/divu/rem/remu/csrrw), as in H2T-2 | h2t3_isa_20261218T044702Z_e7275f |
| Firmware (suites.py fw verilator) | plain 3/3, g1_flat 16/16, g1_gap 16/16 windows PASS | h2t3_fw_20261218T050817Z_1958d3, h2t3_fw_20261218T052532Z_c96e4c, h2t3_fw_20261218T052917Z_453d37 |
| riscv-arch-test (suites.py arch) | 40 PASS / 15 NO_REFERENCE / 7 BUILD_FAIL, same as H2T-2 | h2t3_arch_20261218T045012Z_57ae35 |
| arch split | PASS | h2t3_arch_20261218T045547Z_dfc2a7 |

The first fw runs (h2t3_fw_20261218T044957Z_3a3742, …045003Z_6277b1, …045008Z_71ce31) failed at the Verilator build:
Ubuntu's Verilator rejects a default value on the new `uart_rx` input. `suites.py` already rewrote the stream inputs'
defaults for the same reason; it now also rewrites `uart_rx` and ties it idle in the firmware bench. Kept as failed runs.
The regression log is `regress_h2t3_20261218.log` in the runs folder.

core3.py covers: PLIC register widths (priority 3 bits, enable bits 1-8, threshold), priority[0] reads 0, pending
from reset (UART TX idle and stream output ready), claim side effect and complete, read-only pending (store faults),
narrow access (load access fault), unmapped PLIC offset (store fault); MEI taken (mcause 0x8000000B, claim 5);
priority order, ties to the lowest id, threshold, MEIP in mip with MIE = 0; GPIO change set by an edge, no read side
effect, W1C per bit, source 7; UART RX byte, no read side effect, status, source 6, pop; RX overrun (second byte
dropped, first kept, pop clears); stream input word (source 3), count and pop; sequencer EPOCH -> done (source 1),
flags and acknowledge, RUN of an unconfigured entry -> sticky error (source 2); software nesting (priority-3 source
preempts the priority-1 handler; both return).

Not covered here: source 8 through the PLIC (bus_err itself is H2T-0 directed test 7); formal checks (CPU unchanged,
ADR-0032 H2T-3 item 2); interrupt latency under a running sequencer job for MEI (the §5.1 bound adds 0 cycles for the
combinational gateway).

## Formal (added 2026-12-18; Codex harness 2272df2, rerun by Claude)

SymbiYosys, unbounded prove (ABC PDR) on the real RTL, receipts `h2t3_formal_*` (Codex 110221Z_9bd8f0, Claude rerun
the latest). PLIC P1-P5 (pending = level and not claimed; claim = highest priority above threshold, ties to the lowest id,
0 if none; MEIP = any eligible; exact claim/complete effects incl. invalid ids; no read side effects except claim): PASS.
IO Q1-Q4 with the UART receiver replaced by free byte events (serial decoding is outside the proof; it is the H2
receiver, covered by simulation): RX valid/pop/read, overrun and held byte (pop + arrival takes the new byte and clears
overrun), GPIO change per-bit W1C with set winning, no flag in the 3-cycle warm-up: PASS. Mutants (ABC BMC3 depth 10):
highest-id tie-break breaks P2 (frame 6), W1C-clears-all breaks Q3 (frame 7). No RTL/spec disagreement found.
