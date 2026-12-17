# H2T-1 verification, 2026-12-17

**Partial verification.** H2 compatibility workloads and the stage-1
directed suite pass. Fifteen privileged signatures lack references, three
JAL blocks exceed IMEM, the frozen ISA suite expects CSR instructions to
be illegal and four multiplier proofs are inconclusive. No Spike differential
or hardware signoff was performed. See [ADR-0032](../../docs/research/ADR/ADR-0032-h2t1-core.md)
for the stage limits, open questions and retirement format.

## Directed and paired xsim 2022.2 results

Clean commit `623345d` with RTL from `82f3afc`. The local receipt suffixes
below identify directories under `v2/evidence/runs/h2t1_<check>_<UTC>_<id>`.
The ignored directories retain meta.json with command, Git state and input
hashes. Earlier development runs include dirty and untracked sources.
The final replay at `33a5436` follows whitespace-only changes to the CPU
and suite runner, with documentation in progress.

| Check | Result | Clean ID | Replay ID |
|---|---|---|---|
| core | 11/11 unittest groups, 67 images | e5dc6d | 91ede6 |
| directed | H2T 6/6, H2 negative control 0/6 | 1f7405 | 9c6e5c |
| soc C08 | 12/12 hops, 144 timestamped words equal | fd9b4f | f8f3ea |
| cert B9 | 12/12 certified, 216 timestamped output records equal | 434a97 | ad49bd |

Both targets ended C08 at 258532 cycles, 175283 busy, 37588 retired.
B9 ended at 668298 cycles, 184859 busy, 96442 retired. Both pairs also
passed their original scoreboards. The H2T-0 bench checks #4–8 and #10
including independent flag clears, simultaneous set/clear, reset and
zero-busy completions. Core firmware exercises §2 case 7 by reading
+0x8C0 twice and clearing through +0x410, with wrong-direction faults.

Core checks cover M causes 0–7 and 11, entry and return, halt codes and
debug values, no bus dispatch on precise rejection, narrow legacy dispatch,
all six CSR forms, absent and read-only accesses, WARL, 64-bit carry/wrap,
next-read counter writes, reset MTIP, MSIP priority, masked wake, WFI
retirement before MTI, all 12 custom latencies and two RUN contention cases.
Job receipts dbcded, 7a2107 and 71d10b cover 72/72 oracle-checked hops
across all six G10 models. The ADR lists their sampled maxima.

[Example traces](example/) were extracted from e5dc6d. External image
replay f6d81b reproduced all three files byte for byte.

## Other compatibility checks

* Legacy 55e5e7 passed 5/5 frozen benches. Arbiter, SRAM, ASIC boot,
  loader priority and ASIC streams all passed. The two stream modes
  each ran 372 scenarios with 46 resets. Both CSVs equal G4
  `regress_zmmul_p` exactly. Against G3's earlier multiplier, 63 rows
  per mode differ, precisely the G3-to-G4 delta.
* ISA 852d7e passed 30/30 randomized programs against the ISS, 10174
  retirements including 1226 multiplies, zero mismatches. Frozen directed
  **8/9, FAIL**. The ninth program expects 0x30001073 to halt illegal
  before EBREAK. H2T legally retires CSRRW then halts with cause 9.
  The separate legacy_csrrw image checks the resulting 0x1800 mstatus.
  The old expectation and its failure are retained.
* Firmware uses the original run_fw.py oracle, status and halt checks
  with Verilator timing simulation. Generated copies connect the two idle
  stream inputs explicitly and use the cycle counter for the fork timeout.
  G1 B1 flat 90dde2 and gap bd72fc, hop 128, passed STREAM and DENSE
  for both models, 64/64 classes. The extra three-window gap workload
  at hop 256 (72f8c6) passed scalar STREAM and both B1 modes. Scalar DENSE
  reached the 60M-cycle cap after one window. Retry 4e0d2b with a 130M
  limit and identical IMEM/DMEM SHA-256 values passed 3/3 at 123901933
  cycles with halt 9 and status 1. Across completed firmware cases,
  all 76/76 classes matched.
  The original run_fw.py evidence label in 72f8c6 says xsim even though
  the simulator was Verilator. Subsequent adapters correct that label.

## Offline riscv-arch-test

Legacy 3.9.1 checkout eb66181dd27ff7847e2c3a010705b13490b0bf75,
GCC 13.2.0, P1 linker and signature bench. Boot installs a fallback
handler, clears mfvhalt and restores halt mode at test end. The privilege
prologue installs the suite handler. No downloads or live Spike runs.
Reference words come from successful cached Spike runs in act_build and
act_split. The source and reference hashes are in inputs.sha256.
No reference was generated from DUT data.

| Group | Outcome |
|---|---|
| I, edc8a5 | 32/39 original images matched. Seven exceed the 16 KiB IMEM at link. |
| I split, 8f5667 | 147/147 matched, covering BEQ 21, BGE 23, BGEU 28, BLT 22, BLTU 29, BNE 20 and JAL 4 images. |
| M, edc8a5 | MUL, MULH, MULHSU and MULHU matched. DIV, DIVU, REM and REMU trap illegal as expected pending H2T-2. |
| privilege, edc8a5 | 15/15 executed with structural trap checks, 0 signature comparisons available. |

In total **183 matching signature images**. The seven oversized originals
are the six branches and JAL listed above. The archived splits cover every
branch block. JAL blocks 0, 2 and 3 each exceed IMEM alone (not_run.txt).
The full suite returns nonzero for incomplete coverage.

The 15 NO_REFERENCE cases are ebreak, ecall, misalign-{beq,bge,bgeu,blt,
bltu,bne,jal,lh,lhu,lw,sh,sw}-01 and misalign2-jalr-01. The offline suite
has no corresponding cached signatures. The generated environment moves
its dispatch table to DMEM and uses LA because a data load from .text
faults here. The tests and signature bounds are unchanged. The monitor
checks the instruction at each EPC, cause sequence, tval properties,
cleanup ECALL and final halt. The JAL image also executes five illegal
words in halfword padding. These checks use the observed test layout,
so no privileged signature pass is claimed.

## riscv-formal

Revision c992aa61fdfe0846c5ed90324c596202a1c69b76, pinned offline
LibreLane image in formal.sh. Bounded checks only. Across retries,
**73 distinct checks passed**, with four additional inconclusive checks.

* G3 instruction depth 24, consistency depths 20–32. All 37 RV32I
  instruction checks plus reg, causal, unique and both PC directions pass.
  Receipts 064a88 and 5261aa provide the retirement checks. The initial
  receipt labels the run SIM in error. Its CPU, FSM and CSR hashes match
  the tested design. The then-different SoC and CLINT are outside elab.ys.
  The G3 wrapper ties peripheral inputs low. The PC checks now run with
  exception packets and an interrupt marker in the CSR wrapper.
* CSR and trap depth 16. Receipt 42d2f1 plus f80177 and c87495 passed
  13 fixed-field checks, 9 csrw checks, 7 illegal-address/access checks,
  ill and fault, plus the two PC checks above. Software/timer inputs,
  time data and data rejection are symbolic. A local assertion covers the
  zero HPM ranges and rejects shadow writes. The fixed-field masks,
  tested addresses and taps are explicit in formal_csr.py. The upstream
  checks do not establish every writable WARL transition, all high-half
  semantics, exact free-running counter evolution, device behavior or
  interrupt latency. Directed tests supply complementary coverage.
* MUL, MULH, MULHSU and MULHU timed out in 064a88 (300 s process limit).
  The earlier G3 flow also reported these inconclusive. No reduced depth
  or abstracted product was credited. DIV/REM excluded as in G3.
  No upstream custom-0 instruction model, U/PMP or PLIC checks, tap
  equivalence rerun, mutation or reachability campaign. There is no
  standalone upstream CLINT interrupt checker in this configuration.

## Retained development failures and retries

* Core f5aff5 timed out at WFI. ac38ac failed flag readback. The corrected
  images passed in f700e7 and the expanded suite in e42538. Early paired
  runs b385a7, 41aa0b and e6ff61 are retained alongside clean replays.
* Legacy 6e33af stopped before simulation. 7b1b23 passed the benches and
  failed the G3 CSV comparison described above. The first two job batches
  stopped after two completed models each. The remaining models were rerun.
* Firmware e796f7 stopped during xsim. b1131a, 2e91c3 and 0263a6 failed
  Verilator elaboration on default ports, an overly broad port substitution
  and fork lifetime respectively. The adapters leave production RTL intact.
* Arch e29cd6 and 096bbe had privilege failures, f7e1f9 stopped partway,
  bbd874 reached halt but included secondary handler load faults. cf11e2
  caught cleanup ECALLs and JAL padding with a single-cause monitor.
  edc8a5 explicitly checks those events.
* Formal 064a88 had 13 timeouts and two errors, including a forward
  PC counterexample with omitted trap entries. The db570f multiplier
  cutpoint experiment produced spurious load failures and is excluded.
  Missing yices prevented counterexample replay. 5261aa passed all ten
  selected full-RTL retries. Earlier CSR 8d5410 and PC ca7064 passed.
  Background jobs that outlived their Windows parent had their results
  and logs copied back from their original WSL work directories.
  In 42d2f1 two AIG builds were killed at six-way concurrency. Editing
  the running shell script also disrupted final log collection after all
  33 jobs reported. The raw results were recovered and the two jobs
  independently passed under the lower concurrency setting.

## Reproduction from the worktree root

Use the local venv, Vivado 2022.2 and Ubuntu-D with the preinstalled
tool and signature caches. The ISA and full arch commands intentionally
return nonzero on the reported failure or incomplete coverage. Run both
formal commands. The current pool uses three workers and 1200 s per job.

```powershell
$py = '../venv/Scripts/python.exe'
$h = 'v2/verify/h2t'
& $py -B "$h/core.py"
& $py -B "$h/core.py" "$h/example/images.txt"
foreach ($check in 'directed','soc','cert') { & $py -B "$h/run.py" $check }
& $py -B "$h/legacy.py"
& $py -B "$h/jobs.py"
& $py -B "$h/suites.py" isa
& $py -B "$h/suites.py" fw verilator
& $py -B "$h/suites.py" fw verilator g1_flat
& $py -B "$h/suites.py" fw verilator g1_gap
& $py -B "$h/suites.py" arch
& $py -B "$h/suites.py" arch split
& $py -B "$h/run.py" formal
& $py -B "$h/run.py" csr
```
