# H2T P1 coverage baseline (SIM)

This is a stimulus baseline for owner review. Coverage remains open.

## Reproduce

From PowerShell at the worktree root, with the existing sibling Windows venv and Ubuntu-D WSL interop enabled, run

```powershell
wsl -d Ubuntu-D -- bash v2/verify/coverage/run_cov_h2t.sh
```

The script prints its receipt path. The Windows venv runs the original Python generators and scoreboards and uses Windows Git for worktree metadata. WSL runs the build, simulation, merge and reporting. The build uses one make job, one simulator thread and a 3,300,000 KiB per-process virtual memory limit for Linux build and simulation. This is not an aggregate RAM measurement.

* `prepare.py` uses `h2t/run.py::sources("h2t")` with the Core 3 bench in place of the SoC bench. As in the firmware flow, the simulation copy of fv2_soc drops three unsupported input defaults. The bench drives all three inputs explicitly. All images use 16 clocks per UART bit. No pinned source is written.
* One directed batch uses 67 core, 15 core2 and 9 core3 images. Earlier headers get zero external stimulus. A separate batch uses the ISA suite sequence of 30 calls to `isa_diff.gen` with seed 2, length argument 300 and multiply enabled. Each random image clears the first 64 DMEM words. Reset separates images. SRAM otherwise persists within a batch.
* Verilator 5.020 runs with `--timing --coverage`. The C++ harness writes one database per batch. `verilator_coverage` merges them and writes `annotated/` with threshold one. `code.md` counts merged RTL records with positive counts per source and type. `unhit.csv` identifies every zero record by file, kind, line, column, object and hierarchy. Exclude only tb_core3.sv and the behavioral SRAM model.v from this table. Keep reset, loader, idle and shared logic. The tool's annotation headline uses a different denominator and includes non-RTL files.
* Line points are a statement/block proxy. Branch points are emitted outcomes. Toggle points are the instrumented bit records, including reset activity. The database has no native FSM metric. The bench samples CPU and sequencer enums at active clocks outside reset and observes the terminal CPU state on halt. State visits do not measure transition closure.
* `check.log` runs the existing directed unittest classes and compares random PC, instruction, destination and value against the Python ISS through the last retirement before EBREAK. This check omits the separate ISA bench's final DMEM dump. No firmware, Spike, formal, Docker or CERT-enabled run is included.

## Functional model

`functional.md` lists every missing bin. To process standalone ADR-0032 v1 files, pass their paths or a trace directory to `functional.py`. For example, run `../venv/Scripts/python.exe -B v2/verify/coverage/functional.py v2/verify/h2t/example`. With bare traces the monitor-only groups have no observations. Pass a complete receipt to include both batches and monitor logs.

* Reconstruct GPRs from reset and destination writes. Sample any actual source register before writeback, including old rd for the two accumulate operations. Cross ten register-consuming classes with zero, one, all ones, signed minimum, signed maximum and other. Exclude immediate fields and unknown data. Count ECALL and EBREAK on their synchronous events. Hazards mean adjacent register dependencies (rs1/rs2 RAW, WAW, load-use and accumulator use), independent of hardware stalls.
* Use the CSR decode in h2t_csr.sv, including hardwired-zero HPM ranges. Count explicit successful reads (CSRRW[I] with rd zero suppresses the read) and explicit writes recorded by v1, including legal unchanged writes. Exclude implicit trap and return updates from CSR access bins. The write denominator excludes read-only address encodings.
* Separate real trap entry from compatibility halts. Track exceptions and interrupts on a stack popped by MRET. Require two active interrupt frames for nesting. Compare consecutive privilege fields and distinguish machine interrupt IDs from nonzero PLIC claim reads.
* Replay stored CSR values after each event. Match the first PMP entry in word units, honoring TOR lower bounds, NA4, NAPOT, lock and MPRV. OFF entries never match, so the fourth category is no-match. Credit in-range fetches and aligned data accesses only when predicted permission agrees with observed success or access fault. A fault with PMP permission gets no denial credit. Concurrent rejection by another checker cannot be isolated from v1.
* Retired word stores at 0x20001400 report commands. Status reads at 0x20001800 report latched errors when bit 2 is set. The supplemental bench log also observes accepted command handshakes, sticky error causes, engine subcauses, stream availability/input handshake and engine accept, issue, write-valid and aborting. This catches commands without a successful retirement and errors the software never reads. P=1 excludes the P=4-only engine ALIGN subcause. Sequencer ALIGN remains in scope.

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

## Uncovered items by risk

1. **High, protection and recovery.** Missing PMP read denials for TOR, NA4 and NAPOT, execute denial for TOR, NA4 and no-match, and execute permission for NA4. Line coverage of h2t_pmp alone hides these holes. Prioritize U-mode fetch and MPRV load cases, untouched PMP entries, explicit mtval writes (h2t_csr.sv line 171) and PLIC source 8 (sequencer bus error). Pair the last case with RANGE injection, acknowledgement and EPOCH recovery.
2. **High, streaming integrity.** Exercise INPUT and multi-position CONV, stale/overwrite and alignment failures, bad engine descriptors, cancellation during DENSE and drain. Only BADCMD was seen. The sequencer alone has 87 unhit line/branch points. CINIT and CDRAIN need a separate CERT-enabled configuration.
3. **High, arithmetic.** All custom IDs ran with only zero-valued register operands. custom_exec.sv toggled 82/1,585 points. Add nonzero accumulators, signed extrema, rounding and saturation cases with numerical checks.
4. **Medium, control and integration.** Add legal FENCE, decode rejects, address-boundary JALR/load cases, PLIC invalid completion, UART transmission and legacy accelerator jobs. The DMA, job registers and legacy accelerator account for 120 unhit line/branch points together.
5. **Review for reachability.** Read/write each hardwired counter alias, then separate constant outputs, unused upper address bits, defensive defaults and impossible address corners with evidence. No waivers applied here.

## Proposed closure targets for the owner

* Require 100% of reachable functional bins, including each legal CSR direction, PMP cross, error and recovery case. Require all reachable CPU and sequencer states and all reviewed legal transitions, including abort and trap returns. Transition coverage remains to be instrumented.
* Aim for at least 95% line points, 90% branch outcomes and 85% toggles across in-scope RTL, with 100% of reachable protection and trap decision outcomes. Review remaining holes by source and configuration. Retain raw totals and record any owner-approved exclusion with a reason and evidence before computing adjusted results.
* Require clean scoreboards for credited workloads. Keep CERT-on evidence separate and add explicit numerical and recovery scoreboards before declaring closure.
