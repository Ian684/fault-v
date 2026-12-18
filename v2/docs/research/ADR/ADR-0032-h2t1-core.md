# ADR-0032 — H2T-1 machine traps and retirement trace

Draft for owner and ecosystem review, 2026-12-17. Applies to the H2T variant
of [v0.3.3](../../../spec/h2t_arch.md). H2 and its manifest remain frozen.

## Decisions

* At an instruction boundary in ST_FETCH, check an enabled interrupt first.
  Otherwise, in trap mode reject a PC outside [0, 0x4000) **before** asserting
  the instruction request. This includes MMIO, DMEM, scratch, CLINT and PLIC.
  A bus error on an issued fetch also gives cause 1. Check misaligned taken
  targets on the originating branch or jump, before link writeback.
  Halt mode retains H2's fetch response path.
* In ST_MEM_CHECK classify address, direction, alignment, size and live
  device acceptance before dispatch, upstream of the optional request slice.
  Misalignment wins except for CLINT and the reserved PLIC window. These
  require aligned words even in halt mode. The H2T-0 sequencer fixes and
  flags apply in both modes. Preserve H2's narrow command dispatch in halt
  mode. In trap mode a rejected command cannot reach the sequencer.
  IMEM is loader-written and has no CPU data port.
* The six Zicsr forms use the encoded source field for write intent.
  The CPU takes MSI before MTI. MEIE is writable, MEIP tied low at the SoC.
  Interrupts cannot abort a pending transaction or custom instruction.
  WFI wakes on a locally enabled source, retires, then allows entry.
  The register file, trap state and PC commit on the same rising edge.
* The physical mcycle ticks through fetch and WFI. A write replaces that
  tick and forwards a 64-bit snapshot to the next instruction, including
  cycle[h] reads. Retirement or entry consumes the snapshot. A minstret
  write replaces that instruction's increment. A store to a half of mtime
  replaces the tick on the acceptance edge and preserves the other half.

## Trace contract v1

Run `../venv/Scripts/python.exe -B v2/verify/h2t/core.py images.txt`.
Each image starts with `name imem_words dmem_words cycle_limit` in decimal
except the name (unique ASCII letters, digits, hyphen or underscore).
Follow with that many hexadecimal 32-bit words in increasing address order,
first at 0 then at 0x10000000. No comments or prefixes. Reset between images.
The loader writes only supplied words. Initialize every location read.
Finish with a halt before the limit, for example set mfvhalt then EBREAK.

Each `<name>.trace` has no header. One whitespace-separated line per
retirement, synchronous exception (including a halt) or asynchronous entry.
Order starts at zero per image and includes every line. Sample before the
active edge, using the computed post-write values for the last field.

```text
order pc insn priv rd value addr rmask wmask rdata wdata trap cause epc tval irq irq_cause mfvhalt writes
```

* Order and rd are decimal. Other numbers are hexadecimal without a prefix.
  PC, instruction, data, address, cause, EPC and tval fields have eight
  digits. Privilege is 3. Flags and masks have one digit. rd/value are
  zero without an integer register write, including x0.
* addr is a word-aligned byte address. Mask bit i selects byte lane i of
  the raw word. Compare enabled lanes only. Unused fields are zero.
  Memory fields describe completed loads and stores. A halt-mode rejected
  transaction can have inherited device effects absent from these fields.
* trap=1 denotes a synchronous exception, cause uses mcause numbering even
  on a halt. For a fetch fault insn=0. An IRQ has its own line with irq=1,
  trap=0, pc=epc=next unexecuted PC, insn=cause=tval=0 and the full
  interrupt mcause in irq_cause. No instruction retires on either event.
  mfvhalt is the **pre-edge** bit. For a halt use architectural tval here
  and H2 fault_addr on the debug interface.
* writes is `-` or comma-separated `aaa=vvvvvvvv` pairs. Include explicit
  CSR writes with WARL/ignored bits resolved, MRET's mstatus, and on entry
  mepc, mcause, mtval, mstatus in that order. Exclude free-running increments,
  pending levels and automatic retirement counts. The Spike consumer applies
  the masks and relocation of §9. No Spike execution is part of this receipt.

Example from the timer image, in which WFI retires before MTI

```text
15 0000003c 10500073 3 0 00000000 00000000 0 0 00000000 00000000 0 00000000 00000000 00000000 0 00000000 0 -
16 00000040 00000000 3 0 00000000 00000000 0 0 00000000 00000000 0 00000000 00000040 00000000 1 80000007 0 341=00000040,342=80000007,343=00000000,300=00001880
```

## Interrupt timing

At the default simulation delays the twelve custom operations in encoding
order take 9, 9, 9, 9, 10, 10, 9, 9, 12, 9, 11, 9 cycles from the previous
commit. Use **D_max = 12** for this stage. RQNT8 with MTIP at 110 enters
at 116. A 44-cycle dense RUN first asserted busy at 465. MTIP at 466
entered at 466, before the competing load. MTIP at 467 found the load
in flight, waited through its retirement at 512 and entered at 513.
The measured delays of 0 and 46 satisfy 44 + 12 + 3 = 59. Entry is the
trap edge, with the next fetch one clock later. This exercises the blocking
case without establishing a tight upper bound.

Observed maximum contiguous busy intervals for 12 hops each, P=1, CERT
hardware enabled, normal firmware. The monitor checks their sum against
the SoC busy counter. Zero-busy commands cannot increase the maximum.

| Registered model | Hop | Busy intervals | Max cycles | Total |
|---|---:|---:|---:|---:|
| kws10_primary_flat | 256 | 73 | 6472 | 175283 |
| kws10_gap | 256 | 61 | 6472 | 150311 |
| pu3_flat | 32 | 73 | 2081 | 36738 |
| pu3_gap | 32 | 61 | 328 | 11766 |
| f9_flat | 128 | 73 | 2081 | 71058 |
| f9_gap | 128 | 61 | 1312 | 46086 |

These are sampled C_job values. Different configurations, CERT fallback,
UART backpressure and arbitrary bus delays need separate bounds. An empty
stream pop remains unbounded.

## Staging, deviations and open questions

1. MPP stays M even on MRET. MPRV and TW read zero. U, cause 8, PMP and
   division await H2T-2. The draft misa value 0x40901100 is retained for
   compatibility with §3. It advertises M and U prematurely. Should stage
   builds expose only implemented extensions? Do not infer capabilities
   from this interim value.
2. §2's seven halt-mode exceptions to H2 identity omit newly legal CSR,
   MRET and WFI encodings and CLINT accesses. Stage 1 makes those usable
   at reset and gives controller alignment errors the specified 5/7
   classification. Should the identity claim explicitly exclude these
   extensions? A narrow H2 sequencer store retains §2's exception to the
   no-side-effect rule in §3.1.
3. §3 lists mip reset 0 but §§6.1 and 9 require immediate MTIP. Read 0x80
   at reset. Confirm forwarding across fetch clocks as the intended
   interpretation of next-instruction mcycle visibility.
4. §2 describes +0x8C0 as unmapped on H2, while §6.2 describes a zero
   status word. Use the H2T flags regardless. Keep H2T-0's bus_err rule
   (descriptor RANGE or active engine port beyond word 5119). Confirm
   RANGE classification, PLIC sources including stream levels, UART RX
   pop and GPIO flags in H2T-3. No PLIC, nesting, GPIO change or RX here.
5. Divider latency belongs to H2T-2 per the handoff despite §5.1's earlier
   milestone. Revisit D_max there. The 75 MHz board target and timing
   closure remain open. No FPGA, synthesis or signoff claim.

See [verification results](../../../verify/h2t/RESULTS_H2T1.md).

## H2T-2 — divide, U-mode, PMP (added 2026-12-17)

Implemented in `rtl/h2t/` (H2 RTL unchanged). Results: [RESULTS_H2T2.md](../../../verify/h2t/RESULTS_H2T2.md).
This resolves staging items 1 and 5 above: MPP, MPRV and TW are real, misa's M and U are now implemented.

### Decisions

* **Divider.** `h2t_div.sv`, restoring division on magnitudes, two quotient bits per cycle (16 iterations), sign
  fix-up at the end; divide by zero returns in one cycle (q = all ones, r = dividend). INT_MIN / -1 needs no special
  case (|INT_MIN| / 1 = 2^31, negated = INT_MIN, remainder 0). The H2 decoder (shared, not edited) marks
  funct7 = 1 / funct3 4-7 illegal and clears its controls, so the H2T core recognises the divide itself and restores
  the ALU class and rd write. The unit starts in ST_ALU_EXEC and holds that state while busy; the result replaces
  aluout. Unit latency 17 cycles (1 for x/0); 7-23 cycles retire to retire at the default simulation delays.
* **D_max = 23** (the divide; custom-0 ops stay at <= 12). Target <= 34 met. MTIP raised during a divide entered
  22 cycles later (core2 `irq_div`). The §5.1 bound becomes `max(C_job, U_tx) + 23 + 3`.
* **Privilege.** One bit (M/U). Trap entry: MPP <- current mode, mode <- M. MRET: mode <- MPP, MIE <- MPIE,
  MPIE <- 1, MPP <- U, MPRV <- 0 when returning to U. mstatus MPP WARL keeps the old value on 01/10. CSR access with
  address[9:8] above the mode is illegal; in U, cycle/time/instret(h) need mcounteren CY/TM/IR and hpmcounter3-31
  are illegal (their mcounteren bits read 0). Interrupts: enabled in U regardless of MIE (§5).
* **PMP.** `h2t_pmp.sv`, combinational, two instances: fetch (current mode, X, 4 bytes) checked in ST_FETCH before
  the request together with the IMEM range rule; data (effective mode: MPP when MPRV = 1 in M, R or W, 1/2/4 bytes)
  checked in ST_MEM_CHECK as one more access-fault condition. Addresses are compared in 35 bits so pmpaddr = all ones
  covers the whole 34-bit space without wrap. A write's stored value (`written_value`) applies bits 6:5 = 0, the
  R = 0 W = 1 rule and the locks; the retirement trace reports that stored value.
* With all PMP entries OFF at reset, M-mode accesses are unaffected, so halt mode keeps H2 behaviour: C08 and B9 are
  cycle-identical (258,532 / 668,298).

### Deviations and open questions

1. **Trace contract v1, priv field.** It now carries the mode of the retiring instruction (3 or 0) instead of the
   constant 3. CSR writes in `writes` use the stored value (after WARL/lock rules); for writes to unchanged locked PMP
   registers this is the old value. The Spike consumer must run `--priv=mu`.
2. **Misaligned vs PMP.** For loads/stores the misaligned exception wins over a PMP access fault (the privileged spec
   leaves this order open). Fetch: interrupt, then IMEM range or PMP (cause 1), then misalignment.
3. **Partial overlap.** The core issues only naturally aligned accesses of <= 4 bytes and every region bound is a
   multiple of 4, so an access can never straddle a region edge on H2T. The "any byte / all bytes" rule is still
   implemented and is covered by the unit test (pmp.py, unaligned addresses included).
4. **custom-0 in U-mode** is legal (§8). These ops reach the accelerator directly, not through the data port, so
   PMP does not restrict them; isolating accelerator state from U-mode needs a policy decision (open question).
5. **PMP in halt mode.** The checks are active in both modes. In halt mode a denial halts with the same cause
   numbering; with reset PMP state (all OFF, M-mode) nothing changes for H2 code.
6. **Formal.** All eight M instructions use riscv-formal's ALTOPS (formal-only substitute arithmetic, same handshake
   and latency): `h2t_div.sv` for DIV/REM and an `ifdef RISCV_FORMAL_ALTOPS` result in `fault_v_cpu.sv` for MUL*,
   because ALTOPS switches the spec of both groups at once. Synthesis and simulation do not define it. The real
   arithmetic is verified by simulation (div.py, ISA random differential, arch M suite). In H2T-1 the MUL checks
   timed out under the real spec; bit-flip mutants (FV_MUTANT=mul|div) show the ALTOPS checks are not vacuous. PMP CSRs are not in the upstream
   csrw checks (lock rules make them non-free); they are covered by directed tests.

## H2T-3 — PLIC, external interrupts, nesting, UART RX, GPIO change flags (added 2026-12-18)

Implemented in `rtl/h2t/` (H2 RTL unchanged): `h2t_plic.sv` (new), `fault_v_io.sv` (new, replaces
`v1_zmmul_p/fault_v_io.sv` in the H2T source list), `fv2_soc.sv`, `fv2_seq.sv` (flags port), `fv2_mmio.sv` (stream
input-available port). Spec h2t_arch v0.3.4. Results: [RESULTS_H2T3.md](../../../verify/h2t/RESULTS_H2T3.md).

### Decisions

* **PLIC.** 8 level-triggered sources, one context, standard offsets; pending = level AND NOT claimed; the claim read
  returns the highest priority above the threshold with ties to the lowest id, marks it claimed and is the only access
  with a side effect; a complete write clears claimed for ids 1-8 (others ignored). MEIP = any eligible source, so a
  claim returns non-zero exactly when MEIP is set. Priority 0 never interrupts; priority[0] reads 0, writes ignored.
  Only the listed word registers are PLIC hits; other offsets in the window are unmapped (store/load access fault in
  trap mode). The pending word is read-only (a store faults). The CPU already enforced word-only access to
  0x0C00_0000-0x0FFF_FFFF (cause 5/7, §2). PLIC gateway to MEIP is combinational (0 of the 3 budgeted cycles used).
* **Sources 3/4 (spec v0.3.4).** 3 = stream input holds at least one word, 4 = stream output ready (constant 1:
  `+0x8` has no back-pressure). The v0.3.3 wording described the sensor side, which a CPU handler cannot act on.
* **Halt mode.** The new registers (PLIC, UART RX 0x108, GPIO change 0x208) answer in both modes, like CLINT since
  H2T-1; on H2 they are the unmapped error. Listed as §2 item 8. No registered model, fv2c output or FaultOS path
  touches them on H2.
* **UART RX.** `fault_v_uart_rx` (2-flop synchroniser, frame error drops the byte) feeds a one-byte holding register;
  status bit 2 valid, bit 3 overrun; 0x108 read has no side effect, any full-word write pops and clears overrun; a
  byte arriving in the pop cycle is held. The SoC gets a `uart_rx` port (default 1, idle), so all existing benches and
  the H2 ASIC top compile unchanged; H2C connects it to the boot loader's pin.
* **GPIO change flags.** 2-flop synchroniser plus one-cycle history; set wins over the W1C clear; the first 3 cycles
  after reset flag nothing, so a pin already high at reset is not a change.
* **Nesting** is the software convention of §5 (save mepc/mstatus, raise the threshold, set MIE). Directed test
  `nest`: a priority-3 source preempts the priority-1 handler and both return correctly.

### Deviations and open questions

1. Source 8 (bus_err) is wired like source 1 from the same flags word, but no directed test raises an engine range
   fault through the PLIC; bus_err itself is covered by the H2T-0 directed test 7 (t4 #7).
2. The formal (riscv-formal) checks are CPU-only and already had a free `meip` input; H2T-3 adds no CPU logic, so they
   were not rerun.
3. Ecosystem Spike differential of trace v1 (information from the ecosystem session, 2026-12-18, evidence
   h2t-trace-20261218T041335Z-1ca5b3f1, ecosystem ADR 0040): 12 programs / 170 retirements match. Its three findings:
   misa (RTL 0x40901100 sets U and X for the implemented U-mode and the custom-0 extension; the Spike build reports
   0x40001100) stays an RTL decision, masked in the differential; MTIP pending at reset matches §6.2 (mtimecmp = 0);
   the timer example needs Spike in direct mtvec mode. No change here.

## INT04 multi-model request — evaluation (added 2026-12-18)

Request (ecosystem, owner-approved relay): 2 AI streams + 1 non-AI task interleaved, each output equal to its solo
oracle. Blocked on 2.0 by (1) one sequencer configuration, EPOCH zero-fills every ring; (2) CPU DMEM/scratchpad
accesses wait while a sequencer job runs. H2 is not changed.

Facts from the RTL (rtl/h2t/fv2_seq.sv, fv2_soc.sv): the SoC instance has NR = 5 rings and NL = 8 layer entries;
ring frames live in DMEM/scratchpad, which the CPU can read and write while the sequencer is idle; ring state is
hi / rd_lo / slot_hi per ring (readable at status 0x10–0x27, not writable) plus the CERT head's per-slot maxima
xmax_mem (XS = 64 bytes, neither readable nor writable). Configuration writes are accepted only when idle and are not
read back. EPOCH fills all configured rings and resets all ring state.

Decision:
- **(b) save/restore — planned as H2T-4.** Additive registers at new sequencer offsets (unmapped error on H2, as in
  §2 item 8): writable hi / rd_lo / slot_hi per ring while idle; an xmax_mem read/write window; an EPOCH ring mask
  register (mask 0 = all rings = current behaviour) so one model's rings can be reset without touching the other's.
  Frames themselves are saved by ordinary CPU copies (or left in place when both models' rings fit in memory).
  The ring checks (fv2_ring_chk, proven) are unchanged, but Invariant I after a restore becomes a software contract:
  restore exactly the state saved under the same ring configuration. Acceptance: directed tests that interleave two
  models with save/restore and compare each stream with its solo run bit-for-bit, plus a mutant (restore one wrong
  field) that must fail, plus the H2T regression unchanged.
- **(a) several resident model slots — covered by (b) for small models, no separate hardware.** Two models whose
  rings together fit NR = 5 and layers fit NL = 8 can be co-resident today except for EPOCH; the ring mask removes
  that. Larger models switch by rewriting the layer table (software shadow) plus restore. More rings/entries or
  per-model table banks would cost area and timing on the critical sequencer paths: not planned.
- **CPU DMEM access during jobs — not planned for H2T.** It needs bank-level arbitration between the engine's two
  ports and the CPU, changes the closed timing paths and the cycle counts the C08/B9 gates hold equal to H2. On H2T
  the non-AI task interleaves at job granularity: each RUN is bounded by C_job (§5.1), the sequencer-done PLIC source
  (H2T-3) wakes FaultOS, and the CPU keeps executing from IMEM and MMIO during a job (only data-memory accesses wait).
  Candidate for a later core (H3) only.
Order: after the P5 H2C synthesis/PnR is running (H2T-4 RTL can proceed while PnR runs). Ecosystem keeps INT04
PARTIAL until H2T-4 directed tests pass; spec change h2t_arch v0.4 will be reported (◎).

## H2T-4 — sequencer context save/restore (2026-12-18)

Implemented option (b) in `rtl/h2t/fv2_seq.sv`. See [v0.4.0 §6.2](../../../spec/h2t_arch.md).
The existing registered config pulse writes hi, slot_hi and rd_lo at words 0x80+r, 0x88+r
and 0x90+r. Each sets inited even before EPOCH. Mask word 0x98 persists and reads at
status 0x31. Zero selects all rings. The fill FSM skips unselected words and preserves
unselected ring state without changing the default cycle sequence or ring checks.
The CERT build exposes four maxima per config/status word starting at 0xC0. EPOCH clears
them only when x_ring is selected. Restored frames, Invariant I and the accuracy of
the maxima used for certification are trusted software responsibilities.

### Deviations and open questions

* Correction to the evaluation above. H2 MMIO acknowledges these config stores and its
  sequencer ignores them. Unused status words read zero, including +0x8C0. The separate
  IRQ acknowledge at +0x410 faults on H2. H2T needs no MMIO or CPU decode change.
* Busy writes fault as in H2T-0. S_ERR acknowledges but drops new writes. Recovery EPOCH
  therefore uses the current mask. Reinitialize or restore any damaged unselected ring
  before reuse. Maxima read zero outside idle or without CERT hardware.
* `verify/h2t/core4.py` uses the core3 bench with CERT enabled. Two small two-layer
  CONV models share ring IDs and retain disjoint DMEM frames. CPU loads/stores save
  and restore state. Each mixed stream is compared with its solo words and maxima,
  and solo words with an arithmetic oracle. The separate `--mutant` run increments
  A's restored input slot once. It must fail test_interleave.
* Written, not run in this sandbox. INT04 remains PARTIAL pending simulation and
  regression, including C08/B9 cycle equality. How will FaultOS serialize context
  access across handlers and protect saved maxima? Full FaultOS scheduling with a
  third non-AI task and the cost of copying overlapping frame regions remain open.

### H2T-4 verification by Claude (2026-12-18)

- core4 4/4 PASS; `--mutant` fails test_interleave as intended.
- First full regression (`regress_h2t4.ps1`) FAILED soc and cert: C08 258,469 vs H2 258,532 cycles, B9 also different.
  Bisection (receipts `h2t4bisect_soc_*`): reverting each functional piece did not help; the cause was the refactor
  `wire fill_word = ... fw < rwords(fr)`. `rwords()` reads the module array `r_words`, not an argument, and a function
  call in a continuous assignment is re-evaluated only when its arguments change, so in xsim `fill_word` kept a stale
  value after `r_words` changed and the EPOCH zero-fill ended early. Synthesis would build the intended logic, so this
  was a simulation/synthesis mismatch, not a design change. Fix: index `r_words[fr]` directly. After the fix C08
  258,532 and B9 668,298 are cycle-identical to H2 again, core4 4/4, mutant still caught.
- Latent H2 finding (no change, H2 is signed off and pinned): `rtl/state/fv2_seq.sv` has
  `assign w_valid = (st == S_FILL) ? (fw < rwords(fr)) : ew_valid;`, the same pattern. In H2 the always_ff decides the
  fill progress with a fresh evaluation, so at most the w_valid output can lag in RTL simulation; whether that ever
  changed an H2 RTL result was not checked here (open item), and the synthesized G9 netlist is unaffected. Recorded so no later edit moves the
  comparison into a continuous assignment again.
- Regression otherwise as H2T-3: isa and arch rc=1 only from the known H2/H2T differences (random ISA 0 mismatches);
  fw g1_flat first run failed to build in 8 s (Verilator exit 255, run while three other simulations and two PnR/eqy
  jobs were running); rerun result in RESULTS_H2T4.md.

### Spec question: lifetime of a cancelled DENSE result across EPOCH (2026-12-18; resolved by ADR-0034, 2026-12-19)

Found by the P1 closure tests (`core5` test_abort, COVERAGE_H2T.md "FINDING"). After a cancelled DENSE, status 0x03
reads 0x11 (valid + cancelled); a following EPOCH clears the sticky error (status 0x00) but leaves 0x11 in place. Both
xsim and Verilator agree. RTL check: in both `rtl/state/fv2_seq.sv` (H2, lines 256 and 340) and `rtl/h2t/fv2_seq.sv`
(lines 280 and 390) the result fields `cs_*` are cleared only by reset and when the next CERT-kind DENSE command
starts; EPOCH does not touch them, so H2 behaves the same.
`abi_v1` §3 and `cert_theorem` §5 do not say whether EPOCH invalidates the previous result.
Recommendation (Claude): keep the hardware, and add one sentence to `abi_v1` §3: "The result word (status 0x03) keeps
its last value until reset or until the next CERT-mode DENSE command starts; EPOCH does not clear it. Software must not read a
result from before the last EPOCH as current." This documents existing H2 behaviour, so no RTL, firmware or compiler
change. Owner approved 2026-12-19; applied to `abi_v1` §3 by ADR-0034.

## H2T-5 — registered PLIC notification (2026-12-19)

The routed 13 ns design missed setup by 4.961 ns from threshold through wake and
trap control to mtvec CE. Supersede H2T-3's same-cycle claim/MEIP equivalence.
Register only the reduction of live eligibility, including on idle bus cycles.
Keep claim arbitration live so a second claim cannot select an already claimed
source. A claim response and the MEIP sample taken at that claim agree. A later
claim may return zero and software must then skip completion. Keep local and
global enables, priority and fetch-boundary checks live so CSR changes apply
immediately. See [v0.5.0 §§5–6](../../../spec/h2t_arch.md) for the extra cycle.

The routed instruction-to-counter enables also missed setup. Decode CSR commit
locally and avoid broadcasting trap cancellation to unrelated FSM outputs.
Fault branches leave the default strobes inactive. Preserve error response
handshakes, PC redirection, reset suppression and halt-mode cycle counts.

The first route still carried instruction decode through store alignment,
MMIO preflight and trap priority into PMP register enables. Capture store
direction and size with the operands. Apply CSR writes independently of
trap and return, which cannot coincide with a legal CSR commit. The store
bus payload is meaningful during preflight and the transaction, and may
retain the previous store outside those states. No request is added.

For the BRAM paths include CLINT and PLIC hits in the existing CPU_REQ_DEC
slice. Their address tests are independent of live peripheral state. Compare
global 512-word bank IDs for engine conflicts in parallel with range checks.
The 4096-word split is bank-aligned and an invalid transfer still faults.
See [H2T-5 results](../../../verify/h2t/RESULTS_H2T5.md).

Build 2 (b8d684a) exposed the FSM-to-PMP address mux on the mtval path.
For the third revision capture the next PMP word and access type alongside
PC or ALUOut. Reset selects fetch at zero. Fetch stalls hold that value,
and only ST_ADDR_EXEC sets up a data check. Privilege and PMP configuration
remain live. Compute permission in parallel for each entry, masking it
whenever any lower entry matches. Also decode the arbiter memory request
directly from hits and locks and use low address bits within each aligned
region. Both Vivado starts failed before synthesis, so timing of these
changes remains unknown.
