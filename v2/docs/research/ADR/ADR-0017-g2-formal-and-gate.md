# ADR-0017: G2 extended formal (abort, error, latching) and G2 gate decision

- **Date:** 2026-12-04
- **Status:** ACCEPTED (G2 gate: PASS WITH DOCUMENTED SHORTFALLS; see the end)

## 1. Context

After 9254da5 (descriptor latching, validation, abort), the BMC harness `verify/formal/fv2_dot_engine_formal.sv` was extended so that every descriptor field, `start`, `abort`, the read data and `w_ready` are arbitrary in **every** cycle; the only assumption is `G, M <= 3`, so that jobs finish inside the bound. Validity is not assumed, so invalid descriptors are explored too. Properties:

| ID | Property |
|---|---|
| P1 | write queue <= 4 |
| P2 | in-flight output counter never exceeds 4 (no wrap) |
| P3 | write address/data stable while `w_valid && !w_ready` |
| P4 | a normally completed job wrote exactly M results and issued exactly G*M groups (latched G, M) |
| P5 | no read while idle |
| P6 | a rejected (error) job performs no read or write |
| P7 | after an abort is taken, no read or write until `done` |
| P8 | one `done` per accepted job: no accept while a job is open (P8a), no `done` without an open job (P8b) |

## 2. Solver incident (recorded, not hidden)

yosys 0.33 + yosys-smtbmc + z3 4.8.12 on the extended harness:
- With no memory cap, the z3 run took the whole WSL VM down twice (E_UNEXPECTED; the human approved two `wsl --shutdown`).
- With an 8 GB `ulimit -v`, both modes ended at step 0 with `Solver Error: (error "out of memory")` after about 380 s (`bmc_ext_dual{0,1}_d12.log`).
- Narrowing the descriptor multipliers from 36x36 to 11xAW did not change this.

**Decision:** move to bit-level engines. The LibreLane image (`sha256:62371fe7…`, yosys 0.62, SymbiYosys, yosys-abc) runs `abc bmc3` and `abc pdr`. It has no yices or z3, so counterexamples are replayed with `yosys sim` (`replay.sh`: `async2sync; chformal -lower; sim -r trace_aiw.yw -assert`). The z3 scripts are kept for the record.

## 3. Harness bug found by PDR (not an engine bug)

The first `abc pdr` run returned FAIL in both modes with a 770-step trace. The replay shows that the failing assertion is the old P8 (`dones <= accepts && accepts - dones <= 1`) on 8-bit counters. After 256 jobs (about 3 cycles each, so about 770 steps), `accepts` wraps to 0 while `dones` = 255.

This is a harness modelling error: the property was not a valid statement about unbounded runs. P8 was rewritten with a 1-bit open-job flag (P8a/P8b above). The engine RTL was not changed.

## 4. Results (`verify/formal/g2_formal_result.txt`, `sby_*.log`)

| Job | Engine | Mode | Result |
|---|---|---|---|
| ext_bmc_dual1 (M2) | abc bmc3 | depth 40 | **PASS** P1–P8 (29 s) |
| ext_bmc_dual0 (M1) | abc bmc3 | depth 40 | **PASS** P1–P8 (23 s) |
| mut_f6_stale_done (accept gating reverted) | abc bmc3 | depth 40 | FAIL, as required |
| mut_f7_err_issues (an invalid job still issues) | abc bmc3 | depth 40 | FAIL, as required |
| mut_f8_abort_issues (abort does not stop issue) | abc bmc3 | depth 40 | FAIL, as required |
| ext_prove_dual{1,0} | abc pdr | unbounded | see §5 |

The witness replays (`replay_mutants.sh`, in `g2_formal_result.txt`) show that each mutant fails exactly its target property: f6 → P8a (line 67), f7 → P6 (line 65), f8 → P7 (line 66).

**Evidence class:** FORMAL_BOUNDED, at depth 40 with AW = 6 (64 words) and G, M <= 3. Depth 40 covers several complete jobs including back-to-back accepts, error jobs and aborts at any cycle. It does **not** cover jobs with G or M > 3, or AW = 12.

## 5. Unbounded proof attempt

`abc pdr` (unbounded) with the corrected P8:
- **M2:** INCONCLUSIVE. Stopped by the 3,000 s cap at about frame 456, with no counterexample and no inductive invariant found.
- **M1:** stopped by the operator after about 5 minutes, once M2 had come back inconclusive. M1 has the same datapath cone, so it was not expected to converge either. This is not a result.

Likely cause: P3 pulls the 4-entry 32-bit result queue and the accumulator into the cone of influence, and PDR does not converge on that datapath. A control-only proof (P3 removed, or data abstracted to 1 bit) is the next step. It is tracked for G5, where the engine gets its state-ring wrapper.

**No unbounded claim is made.** The evidence class stays FORMAL_BOUNDED (depth 40).

## 6. G2 gate decision

| Row | Status | Basis |
|---|---|---|
| E12 | PASS | perf counters, conservation checker, 3/3 mutants (G02 §1) |
| E13 | PARTIAL | A0/M1/M2 intervals and stall counters measured; no written roofline / bytes-per-MAC document for the SoC yet |
| E14 | PASS | M1 vs M2 at the same RTL, flow and clock; bandwidth from the real SRAM macro port model, not assumed (ADR-0015) |
| E15 | PARTIAL | ready/valid stability, no lost or duplicated results, abort and reset are formally checked (depth 40) and simulated; **tag wrap** belongs to the state rings, which do not exist in RTL yet (G5) |
| E16 | PASS | LENGTH / RANGE / OVERLAP rejected with no memory access (sim ERRCASE + formal P6, mutant f7 killed). Alignment is by construction (word addresses only). Ownership is not modelled in a single-master engine: recorded as a limitation, to be re-checked at SoC integration |

**Gate: PASS WITH DOCUMENTED SHORTFALLS.** Work that depends only on the engine contract (G3 CPU, G4 MAC/dataflow) may proceed. E13 and E15 stay PARTIAL and are carried into G5/G7 (state rings, SoC integration). No acceptance criterion was lowered.
