# H2T P1 coverage (SIM)

The directed follow-up closes the targeted functional bins. Whole-SoC coverage remains open.

## Reproduce

From PowerShell at the worktree root, with the existing sibling Windows venv and Ubuntu-D WSL interop enabled, run

```powershell
wsl -d Ubuntu-D -- bash v2/verify/coverage/run_cov_h2t.sh
```

The script prints its receipt path. The Windows venv runs the original Python generators and scoreboards and uses Windows Git for worktree metadata. WSL runs the build, simulation, merge and reporting. The two builds run serially with one make job, one simulator thread and a 2,700,000 KiB per-process virtual memory limit for Linux build and simulation. This is not an aggregate RAM measurement.

* `prepare.py` uses `h2t/run.py::sources("h2t")` with the Core 3 bench in place of the SoC bench. As in the firmware flow, the simulation copy of fv2_soc drops three unsupported input defaults. The bench drives all three inputs explicitly. All images use 16 clocks per UART bit. No pinned source is written.
* One directed batch uses 67 core, 15 core2, 9 core3 and 25 core5 images. Earlier headers get zero external stimulus. A separate batch uses the ISA suite sequence of 30 calls to `isa_diff.gen` with seed 2, length argument 300 and multiply enabled. Each random image clears the first 64 DMEM words. Reset separates images. SRAM otherwise persists within a batch.
* Verilator 5.020 runs with `--timing --coverage`. The C++ harness writes one database per batch. See `base/` for SEQ_CERT=0 (directed and ISA), `cert/` for SEQ_CERT=1, and the receipt root for merged `code.md`, `functional.md`, `merged.dat` and `unhit.csv`. `verilator_coverage` merges them and writes `annotated/` with threshold one. `code.md` counts merged RTL records with positive counts per source and type. `unhit.csv` identifies every zero record by file, kind, line, column, object and hierarchy. Exclude only tb_core3.sv and the behavioral SRAM model.v from this table. Keep reset, loader, idle and shared logic. The tool's annotation headline uses a different denominator and includes non-RTL files.
* Line points are a statement/block proxy. Branch points are emitted outcomes. Toggle points are the instrumented bit records, including reset activity. The database has no native FSM metric. The bench samples CPU and sequencer enums at active clocks outside reset and observes the terminal CPU state on halt. State visits do not measure transition closure.
* `check.log` runs the existing directed unittest classes and compares random PC, instruction, destination and value against the Python ISS through the last retirement before EBREAK. This check omits the separate ISA bench's final DMEM dump. The CERT build runs core4 and a full-mode head job as described below. No firmware, Spike, formal or Docker run is included.

## Functional model

`functional.md` lists every missing bin. To process standalone ADR-0032 v1 files, pass their paths or a trace directory to `functional.py`. For example, run `../venv/Scripts/python.exe -B v2/verify/coverage/functional.py v2/verify/h2t/example`. With bare traces the monitor-only groups have no observations. Pass a complete receipt to include all three batches and monitor logs.

* Reconstruct GPRs from reset and destination writes. Sample any actual source register before writeback, including old rd for the two accumulate operations. Cross ten register-consuming classes with zero, one, all ones, signed minimum, signed maximum and other. Exclude immediate fields and unknown data. Count ECALL and EBREAK on their synchronous events. Hazards mean adjacent register dependencies (rs1/rs2 RAW, WAW, load-use and accumulator use), independent of hardware stalls.
* Use the CSR decode in h2t_csr.sv, including hardwired-zero HPM ranges. Count explicit successful reads (CSRRW[I] with rd zero suppresses the read) and explicit writes recorded by v1, including legal unchanged writes. Exclude implicit trap and return updates from CSR access bins. The write denominator excludes read-only address encodings.
* Separate real trap entry from compatibility halts. Track exceptions and interrupts on a stack popped by MRET. Require two active interrupt frames for nesting. Compare consecutive privilege fields and distinguish machine interrupt IDs from nonzero PLIC claim reads.
* Replay stored CSR values after each event. Match the first PMP entry in word units, honoring TOR lower bounds, NA4, NAPOT, lock and MPRV. OFF entries never match, so the fourth category is no-match. Credit in-range fetches and aligned data accesses only when predicted permission agrees with observed success or access fault. A fault with PMP permission gets no denial credit. Concurrent rejection by another checker cannot be isolated from v1.
* Retired word stores at 0x20001400 report commands. Status reads at 0x20001800 report latched errors when bit 2 is set. The supplemental bench log also observes accepted command handshakes, sticky error causes, engine subcauses, stream availability/input handshake and engine accept, issue, write-valid and aborting. This catches commands without a successful retirement and errors the software never reads. P=1 excludes the P=4-only engine ALIGN subcause. Sequencer ALIGN remains in scope.

## P1 directed follow-up (SIM)

Compare the supplied [before receipt](../../evidence/runs/p1_cov_h2t_20261218T123939Z_7b5c7e/) at `96aee3d` with the after receipt `p1_cov_h2t_20261218T130123Z_e3e54f` (its folder was not kept; the rerun on main below is) at `287f605` plus the working changes hashed in `meta.json`. Both are local ignored runs. The same bench, monitor, bin definitions, RTL scope and random sequence apply. The shell runner picks up core5 through `prepare.py` and checks it through `check.py`.

The run grew from 121 to 146 images (25 new directed images) and from 12,767 to 19,383 events. All 46 tests passed, up from 35. The same 10,174 random retirements matched the ISS. See `check.log`, `functional.md`, `code.md` and `unhit.csv` in the new receipt.

| Functional bin group | Before | After |
|---|---:|---:|
| PMP mode/access/outcome | 17/24 | 24/24 |
| PLIC claims | 7/8 | 8/8 |
| Instruction classes | 17/18 | 18/18 |
| CPU states | 21/22 | 22/22 |
| Register corners | 42/60 | 50/60 |
| CSR reads | 38/195 | 195/195 |
| CSR writes | 20/126 | 126/126 |
| Commands | 3/4 | 4/4 |
| Sequencer errors | 1/5 | 5/5 |
| Engine errors | 0/3 | 3/3 |
| Sequencer states | 6/13 | 11/13 |
| Stream/feed | 5/6 | 6/6 |

All other functional groups stayed full. The remaining misses are five register values each for JALR and load (zero, one, minus one, signed min and max) and the CERT-only CINIT and CDRAIN states. No exclusions added.

| RTL points | Before | After |
|---|---:|---:|
| SoC line | 427/578 (73.9%) | 462/578 (79.9%) |
| SoC branch | 371/570 (65.1%) | 407/570 (71.4%) |
| SoC toggle | 7,772/21,296 (36.5%) | 9,826/21,296 (46.1%) |
| fv2_seq line | 40/76 | 62/76 |
| fv2_seq branch | 29/80 | 50/80 |
| fv2_dot_engine2 branch | 29/44 | 41/44 |
| custom_exec toggle | 82/1,585 | 1,494/1,585 |
| h2t_csr line | 57/58 | 58/58 |

### What the new images check

* PMP (§§4.2, 7). U fetch fails at 0x100 for entry-zero TOR, NA4 and no match. The NA4 execute-only grant retires one instruction before the next fetch faults at 0x104. Locked M reads exercise TOR from zero, NA4, 8-byte NAPOT (both words) and all-ones NAPOT after attempted address and permission changes. The smaller regions also allow an outside read.
* Partial overlap has a reachability limit. In `core5_cross`, U executes LW and SW at 0x10000002 across the end of a four-byte RW grant with a later all-space grant. Both fault with that mtval and the two aligned words remain intact. Causes 4 and 6 take priority. An aligned byte, halfword or word cannot straddle a G=0 boundary, so this does not isolate a PMP partial-match denial.
* FENCE retires with no write, FENCE.I traps with cause 2 and mtval 0x100f, and register, mscratch and DMEM sentinels survive. All 12 custom operations run eight operand pairs each against `final/design/reference.py::execute`, including nonzero old rd, saturation and signed rounding ties.
* The §3 sweep checks 195 M reads and repeats in U with mcounteren 0 and 7. It checks illegal instruction, PC and mtval for denied reads, compares live counters to bench clocks and successful retirement counts, and reads back ignored and writable fields.
* INPUT fills a ring, and three CONV positions advance the output head to 2. Error images check status before and after RELEASE and after EPOCH. They cover missing input, unreleased overwrite, byte-offset misalignment, unconfigured RUN and DENSE_BUF with zero groups, weight word 5120 or destination aliasing weights. RANGE raises PLIC 8. A second claim returns zero, completion lets the high level reassert, and W1C plus completion removes it while source 2 remains. A separate failed EPOCH fill at word 5120 checks physical rejection and retry after repairing the ring. EPOCH clears the sticky sequencer error, while bus_err requires its own acknowledgment.

### FINDING — cancellation result lifetime across EPOCH

`abi_v1` §3 specifies EPOCH recovery for the sticky error in status 0x00. `cert_theorem` §5 specifies valid and cancelled on cancel. Neither defines whether a new EPOCH invalidates the previous DENSE cancellation result in status 0x03. If results are epoch-local, software would expect valid to clear. Both simulators instead show **0x11 before and after EPOCH** at 0x2000180c (PC 0x14c and 0x1a4). The error status correctly reads 0x00020001 after recovery. The test checks the cancellation, unchanged destination and error recovery and records the final result read without assuming a lifetime. This is a specification question, with no confirmed RTL violation.

Exact program in `directed/images.txt` under `core5_abort` and the standalone `abort.trace`. Write entry 0 at 0x20001100 in ascending words (hex) `2 0 00800001 20 80 10 1 02000100`. Issue EPOCH, poll busy clear, acknowledge done with 1, store 0x12345678 at 0x10000400, RUN 0 (0x00200000), read busy, write 1 to 0x20001404, poll idle, read status, result and destination, issue EPOCH, poll idle, read status, flags and result, then EBREAK.

### Standalone XSim receipts

Run `../venv/Scripts/python.exe -B v2/verify/h2t/<suite>.py` from the root. Each local receipt under `v2/evidence/runs/` contains `tests.txt`.

| Suite | Passed | Receipt |
|---|---:|---|
| core | 11 | h2t2_core_20261218T125710Z_1c5aa7 |
| core2 | 15 | h2t2_core2_20261218T125742Z_28f625 |
| core3 | 9 | h2t3_core3_20261218T125807Z_5dd905 |
| core5 | 11 | p1_core5_20261218T130126Z_44016a |

## First measurement

Local ignored receipt [p1_cov_h2t_20261218T123710Z_39d24c](../../evidence/runs/p1_cov_h2t_20261218T123710Z_39d24c/) records base commit `50adc722bbc3636f5e1026c9c45c53f49a1c5e8f` with the coverage directory untracked. See `meta.json` for input hashes and image names. The complete run covers 121 images and 12,767 v1 events, including exceptions and interrupts. All 35 directed tests passed and 10,174 random retirements matched the ISS.

| RTL scope | Line points | Branch outcomes | Toggle points |
|---|---:|---:|---:|
| Whole SoC | 427/578 (73.9%) | 371/570 (65.1%) | 7,772/21,296 (36.5%) |
| fault_v_cpu | 19/19 | 24/24 | 1,353/1,782 |
| control_fsm | 46/53 | 40/44 | 353/460 |
| h2t_csr | 57/58 | 24/24 | 889/1,299 |
| h2t_pmp | 8/8 | 2/2 | 98/212 |
| fv2_seq | 40/76 | 29/80 | 483/3,408 |

The module rows are selected subsets. The whole-SoC row includes legacy accelerators and peripherals. The raw annotation headline (1,600/2,226) is separate from these point counts.

| Functional group | Hit/total | Missing |
|---|---:|---|
| Instruction classes | 17/18 | FENCE |
| Register corners | 42/60 | CSR one/min/max, custom all except zero, JALR and load all except other |
| Explicit CSR reads | 38/195 | 157 addresses below |
| Explicit CSR writes | 20/126 | 106 addresses below |
| Synchronous traps | 10/10 | None |
| Machine interrupts | 3/3 | None |
| PLIC claims | 7/8 | ID 8 |
| Nested interrupts | 1/1 | None, two MEIs in core3_nest |
| Privilege changes | 2/2 | None |
| Custom-0 IDs | 12/12 | None |
| PMP mode/access/outcome | 17/24 | Seven combinations below |
| Adjacent dependencies | 5/5 | None |
| Commands | 3/4 | INPUT |
| Sequencer errors | 1/5 | STALE, OVERWRITE, ALIGN, ENGINE |
| Engine errors | 0/3 | LENGTH, RANGE, OVERLAP |
| CPU state visits | 21/22 | FENCE_COMMIT |
| Sequencer state visits | 6/13 | POS1, POS2, CHK, INCHK, ABORTW, CINIT, CDRAIN |
| Stream/feed events | 5/6 | Abort |

Unhit CSR addresses in hexadecimal, inclusive ranges

* Reads missed `305 324-33e 3a2 3b2-3bf b04-b1f b80 b82-b9e c04-c1f c83-c9e`.
* Writes missed `30a 310 31a 320 323-33f 343 344 3a2 3b3-3be b03-b1f b83-b9f`.

## Uncovered items by risk at baseline

1. **High, protection and recovery.** Missing PMP read denials for TOR, NA4 and NAPOT, execute denial for TOR, NA4 and no-match, and execute permission for NA4. Line coverage of h2t_pmp alone hides these holes. Prioritize U-mode fetch and MPRV load cases, untouched PMP entries, explicit mtval writes (h2t_csr.sv line 171) and PLIC source 8 (sequencer bus error). Pair the last case with RANGE injection, acknowledgement and EPOCH recovery.
2. **High, streaming integrity.** Exercise INPUT and multi-position CONV, stale/overwrite and alignment failures, bad engine descriptors, cancellation during DENSE and drain. Only BADCMD was seen. The sequencer alone has 87 unhit line/branch points. CINIT and CDRAIN need a separate CERT-enabled configuration.
3. **High, arithmetic.** All custom IDs ran with only zero-valued register operands. custom_exec.sv toggled 82/1,585 points. Add nonzero accumulators, signed extrema, rounding and saturation cases with numerical checks.
4. **Medium, control and integration.** Add legal FENCE, decode rejects, address-boundary JALR/load cases, PLIC invalid completion, UART transmission and legacy accelerator jobs. The DMA, job registers and legacy accelerator account for 120 unhit line/branch points together.
5. **Review for reachability.** Read/write each hardwired counter alias, then separate constant outputs, unused upper address bits, defensive defaults and impossible address corners with evidence. No waivers applied here.

## Proposed closure targets for the owner

* Require 100% of reachable functional bins, including each legal CSR direction, PMP cross, error and recovery case. Require all reachable CPU and sequencer states and all reviewed legal transitions, including abort and trap returns. Transition coverage remains to be instrumented.
* Aim for at least 95% line points, 90% branch outcomes and 85% toggles across in-scope RTL, with 100% of reachable protection and trap decision outcomes. Review remaining holes by source and configuration. Retain raw totals and record any owner-approved exclusion with a reason and evidence before computing adjusted results.
* Require clean scoreboards for credited workloads. Keep CERT-on evidence separate and add explicit numerical and recovery scoreboards before declaring closure.

## Rerun on main with H2T-4 merged (Claude, 2026-12-18)

Commit f39171f (core5 cherry-picked onto main after the H2T-4 merge): core5 11/11 PASS on the H2T-4 RTL; coverage
`p1_cov_h2t_20261218T130536Z_34dd3c`: line 462/587 (78.7 %), branch 412/586 (70.3 %), toggle 9,832/21,307 (46.1 %).
Totals grow by 9 line / 16 branch points because H2T-4 added the context-register logic to `fv2_seq`, which this runner
does not exercise: core4 (save/restore, EPOCH mask) needs the CERT-enabled bench and a data section, so it is not in
`prepare.py` yet. Open item: add core4 (and the two CERT-only sequencer states) with a SEQ_CERT=1 coverage build.

## Core4 and full-mode CERT coverage (SIM, 2026-12-18)

The [two-build receipt](../../evidence/runs/p1_cov_h2t_20261218T143025Z_3711d9/) records
`a05faff` plus the working changes hashed in `meta.json`. Verilator 5.020 reproduced the
[before run](../../evidence/runs/p1_cov_h2t_20261218T130536Z_34dd3c/) exactly on the original workload.

| Whole SoC | Images | Events | Line | Branch | Toggle | Sequencer states |
|---|---:|---:|---:|---:|---:|---:|
| Before, 34dd3c | 146 | 19,383 | 462/587 (78.7%) | 412/586 (70.3%) | 9,832/21,307 (46.1%) | 11/13 |
| SEQ_CERT=0 | 146 | 19,383 | 462/587 (78.7%) | 412/586 (70.3%) | 9,832/21,307 (46.1%) | 11/13 |
| SEQ_CERT=1 | 7 | 16,222 | 306/610 (50.2%) | 338/624 (54.2%) | 8,070/22,221 (36.3%) | 12/13 |
| Merged | 153 | 35,605 | 522/659 (79.2%) | 480/644 (74.5%) | 12,586/24,568 (51.2%) | 13/13 |

The merged report gains 0.5, 4.2 and 5.1 percentage points respectively using the displayed percentages.
Verilator combines matching records. It keeps separate records for the two specializations of
`fv2_soc.sv` (+49 line, +20 branch, +2,347 toggle) and adds `fv2_cert_unit.sv` (+23, +38, +914).
The sequencer denominator stays fixed. No waivers were applied.

* `core4.write_images` generates regs, busy, mask, mixed, solo0 and solo1 with all 48 words of
  `params(0) + params(1)` per image. Both runners use the same bench substitution, trace checks
  and Stage4 suite. See `cert/images.txt`, `cert/values.json` and `check.log`.
* Core4 tracks maxima during CONV. The seventh image in `cert_head.py` runs the CERT entry itself.
  It initializes the pair tables over MMIO, processes 32 zero frames with zero FC1 weights and
  unit biases, then computes ten tied logits with unit FC2 weights and zero biases. The test checks
  idle status, two completed jobs, result 0x100041 (16 steps and valid logits), 16 hidden ones and
  ten logits of 16. Only this image visited CINIT and CDRAIN (2,093 and 2,515 active clocks in
  `cert/sim.log`, state IDs 9 and 10). The original workload supplies ABORTW.
* All 51 tests passed, including all four Stage4 tests and the new head check. The ISS matched
  10,174 retirements. The only missing functional bins are the ten JALR/load operand corners.

### Remaining fv2_seq points

| Build | Line | Branch | Toggle |
|---|---:|---:|---:|
| SEQ_CERT=0 | 62/85 | 55/96 | 667/3,419 |
| SEQ_CERT=1 | 69/85 | 67/96 | 958/3,419 |
| Merged | 76/85 | 81/96 | 1,171/3,419 |

The merged [unhit.csv](../../evidence/runs/p1_cov_h2t_20261218T143025Z_3711d9/unhit.csv)
lists all zero records for `v2/rtl/h2t/fv2_seq.sv` by location, object and scope.

* **9 line points** — case items at 119, 257, 265, 305 and 453, pre-init rejection at 333,
  backwards and empty CONV requests at 343 and 344, and overwrite at 372.
* **15 branch outcomes** — else at 115, 254, 258, 259, 260, 310, 315 and 352, and if at
  319, 335, 348, 418, 428, 445 and 450. These include class-only early abort and certified
  completion, invalid INPUT/RELEASE, DENSE_RING release and cancellation paths.
* **2,248 toggle points** — the largest groups are `l_m` (126), `l_k` (124), `h_mem` (112)
  and `l_inbuf` (106). State visits alone leave transition and bit coverage open.
