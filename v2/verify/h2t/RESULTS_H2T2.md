# H2T-2 results — RV32M divide, U-mode, PMP

Spec: [h2t_arch v0.3.3](../../spec/h2t_arch.md) §3-§5, §7, §8. Decisions and deviations:
[ADR-0032, H2T-2 section](../../docs/research/ADR/ADR-0032-h2t1-core.md). RTL: `rtl/h2t/` only (H2 untouched).
Commits: c4f6f1a (divide, U-mode, PMP), bd0d7f6 (one word-granular PMP checker), 5722224 (formal netlist fix, runner).
Done by Claude (owner, 2026-12-17: "codex的部分你先做吧"); the Codex brief `docs/handoff/codex_task_h2t2.txt` defined
the scope and checks.

Evidence class SIM unless stated (formal: BMC; area: SYNTH). Every receipt is under `v2/evidence/runs/`.

## What was built

| Item | Implementation |
|---|---|
| div/divu/rem/remu | `h2t_div.sv`: restoring, 2 bits/cycle, 16 iterations; x/0 in 1 cycle; INT_MIN/-1 by construction |
| Divide latency | unit 17 cycles; 7-23 cycles retire to retire; **D_max = 23** (target <= 34) |
| U-mode | `h2t_csr.sv`: priv bit, MPP WARL 00/11, MPRV, TW, mret to U, ecall cause 8, CSR privilege, mcounteren |
| PMP | `h2t_pmp.sv`: 16 entries, OFF/TOR/NA4/NAPOT, L, G = 0; one checker for fetch (ST_FETCH) and data (ST_MEM_CHECK) |
| PMP CSRs | pmpcfg0-3 (bits 6:5 = 0, R=0 W=1 stores W=0, locked bytes kept), pmpaddr0-15 (locked, and below a locked TOR) |
| Trace | priv field = mode of the retiring instruction (0/3); CSR writes show the stored value |

## Results

| Check | Result | Receipt |
|---|---|---|
| H2T-2 directed (core2.py), 15 tests | 15/15 PASS | h2t2_core2_20261217T115235Z_c904ea |
| Divider unit (div.py): 576 corner + 200,000 random pairs vs ISA reference | 0 errors, max 17 cycles | h2t2_div_20261217T115308Z_7be710 |
| PMP checker (pmp.py): 50,000 random configs/accesses vs byte-level reference | 0 mismatches (20,627 denied) | h2t2_pmp_20261217T115321Z_44dde0 |
| H2T-1 directed (core.py), 11 tests | 11/11 PASS | h2t2_core_20261217T115250Z_a99791 |
| H2T-0 directed (run.py directed) | h2t 6/6 PASS (h2 fails them, no traps) | h2t2_directed_20261217T115334Z_fc9ddc |
| C08 (run.py soc) | h2 = h2t = **258,532** cycles, 12/12 hops | h2t2_soc_20261217T115410Z_58794a |

core2.py covers: divide values (16 operand pairs x 4 ops, including x/0, INT_MIN/-1, sign of rem), divide latency,
interrupt during a divide (MTIP at 129, entry 151: 22 cycles), ecall from U, illegal CSR/mret/mcycle access in U,
mcounteren (cycle/instret allowed, time and hpmcounter3 illegal), wfi in U with TW = 1 (illegal) and TW = 0
(wakes, interrupt taken in U with MIE = 0), MPP WARL (01/10 keep), MPRV (M-mode load checked as U faults, passes
with MPP = M), PMP TOR (U store to IMEM denied, read-only DMEM, MMIO without entry), NAPOT and NA4 bounds,
priority (lower entry wins), fetch without X (cause 1, tval = pc), locks (M-mode store to a locked R-only entry
faults; locked cfg byte and pmpaddr, and pmpaddr below a locked TOR, ignore writes; 0xff -> 0x9f, R=0 W=1 -> W=0),
custom-0 ops legal in U.

## Regression (`regress_h2t2.ps1`, RTL bd0d7f6 + flow 5722224)

| Suite | rc | Result | Receipt |
|---|---:|---|---|
| core2 | 0 | 15/15 | h2t2_core2_20261217T115235Z_c904ea |
| core | 0 | 11/11 | h2t2_core_20261217T115250Z_a99791 |
| div (200,000 vectors) | 0 | 0 errors | h2t2_div_20261217T115308Z_7be710 |
| pmp (50,000 vectors) | 0 | 0 mismatches | h2t2_pmp_20261217T115321Z_44dde0 |
| directed | 0 | H2 = H2T words and counters | h2t2_directed_20261217T115334Z_fc9ddc |
| soc | 0 | H2 = H2T | h2t2_soc_20261217T115410Z_58794a |
| cert | 0 | H2 = H2T | h2t2_cert_20261217T115454Z_1c7b38 |
| legacy | 0 | PASS | h2t2_legacy_20261217T115551Z_ccf6a2 |
| jobs | 0 | PASS | h2t2_jobs_20261217T120201Z_e51809 |
| isa | 1 | random differential PASS (30 programs, 10,174 retired, 1,226 MUL, 0 mismatches); 5 frozen H2 directed cases differ as expected (div, divu, rem, remu expect the Zmmul illegal halt; csrrw expects CSRs absent) | h2t2_isa_20261217T120432Z_f291e3 |
| fw verilator | 0 | 3/3 modes PASS | h2t2_fw_20261217T120702Z_134f7c |
| fw verilator g1_flat | 0 | 2/2 PASS, 16/16 windows agree | h2t2_fw_20261217T122503Z_09f0d1 |
| fw verilator g1_gap | 0 | 2/2 PASS, 16/16 windows agree | h2t2_fw_20261217T122903Z_537ceb |
| arch | 1 | 40 PASS, 15 NO_REFERENCE, 7 BUILD_FAIL (oversized branch/jal tests; covered by split) | h2t2_arch_20261217T123255Z_997ea8 |
| arch split | 0 | 147/147 PASS | h2t2_arch_20261217T123713Z_fb62e6 |

## Formal (riscv-formal, abc bmc3; RTL with the MUL ALTOPS form, flow below)

| Run | Result | Receipt |
|---|---|---|
| Instruction/consistency checks, ALTOPS | 48/48 PASS: 37 RV32I insn, 8 M-extension insn (MUL* and DIV/REM under ALTOPS), reg, causal, unique | h2t2_formal_20261217T131247Z_d98f67 |
| CSR, trap and PC checks | 33/33 PASS: 13 fixed-field, 9 csrw, 7 illegal-address, ill, fault, pc_fwd, pc_bwd | h2t2_csr_20261217T130016Z_f185ba |
| MUL mutant (bit 0 of the ALTOPS product flipped) | engine FAIL on all 4 MUL* checks | h2t2mutmul_formal_20261217T135031Z_843cd1 |
| DIV mutant (bit 0 of the ALTOPS quotient flipped) | engine FAIL on all 4 DIV/REM checks | h2t2mutdiv_formal_20261217T125055Z_08dea0 |

ALTOPS (riscv-formal's alternative arithmetic) replaces the M-extension result with (rs1 ± rs2) ^ mask in both the spec
and the RTL (`ifdef RISCV_FORMAL_ALTOPS` in `fault_v_cpu.sv` and `h2t_div.sv`), so BMC checks decode, FSM path,
operand routing, latency handling and write-back of all eight M instructions. The arithmetic itself is covered by
simulation: 200,000 divider vectors, the ISA random differential (1,226 MUL retirements) and the arch M suite. In
H2T-1 the four MUL checks timed out under the real spec; they now pass under ALTOPS. The mutants' ERROR rc=16 is the
counterexample replay, which needs yices (not in the image); the engine verdict is FAIL.

Earlier formal receipts, kept:
- h2t2_formal_20261217T115646Z_1fde96: 44 PASS, MUL* FAIL at frame 24. ALTOPS was on but the multiplier had no
  ALTOPS form yet, so the spec and the RTL computed different functions (flow error, not an RTL bug).
- h2t2_csr_20261217T123837Z_37211d: 33 FAIL, all on the wrapper's local HPM assertion at frame 13. That assertion
  predated U-mode and required HPM reads never to trap; a U-mode HPM access correctly traps (mcounteren HPM bits are
  hardwired 0, 0x323/0xB03 are M-level). Fixed in formal_csr.py: U-mode accesses must trap; the M-mode rule is
  unchanged. h2t2_csr_20261217T125831Z_b36525 is a diagnostic run with rvfi_mode pinned to 3 (still failed, which
  ruled out the mode report).
- h2t2_formal_20261217T115235Z_96bb65 and the 11:4x/11:5x receipts: ERROR from the unmapped $bwmux (fixed in 5722224).

## Area (SYNTH, yosys + sky130_fd_sc_hd TT, CPU module only)

| CPU | Area um^2 | Cells |
|---|---:|---:|
| H2 | 178,927 | 28,284 |
| H2T-1 | 202,870 | 31,448 |
| H2T-2, first version (two byte-level PMP checkers) | 303,407 | 66,473 |
| H2T-2, committed (one word-granular checker) | 252,719 | 43,505 |

## Not done / limits

* No Spike run here (the ecosystem runs the differential from the traces with `--priv=mu`).
* Partial-overlap PMP accesses cannot occur on this core (aligned <= 4-byte accesses, 4-byte bounds); the checker is
  word-granular. The byte-level reference in pmp.py is the spec model.
* custom-0 ops in U are not restricted by PMP (ADR open question).
* PLIC, nesting, GPIO flags, UART RX: H2T-3.
