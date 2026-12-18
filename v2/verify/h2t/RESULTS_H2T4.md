# H2T-4 results: sequencer context save/restore and EPOCH ring mask (2026-12-18)

Spec: [h2t_arch v0.4.0](../../spec/h2t_arch.md) (sequencer context registers, item 9 of the halt-mode list).
Decisions: [ADR-0032](../../docs/research/ADR/ADR-0032-h2t1-core.md), INT04 evaluation and H2T-4 sections.
RTL: `rtl/h2t/fv2_seq.sv` only (H2 untouched). Implementation Codex 680d2d3; fix and verification Claude 6d82475.

## What it adds

Per-ring `hi`, `slot_hi`, `rd_lo` and the per-frame CERT maxima can be read and written back, so software can save one
model's sequencer state and restore it after running another model (INT04 multi-model). EPOCH can be limited to a ring
mask (0 = all rings, the H2 behaviour). Writes are accepted only while the sequencer is idle. H2 programs never touch
these addresses, and the regression below shows H2T keeps H2's cycle counts exactly.

## Bug found and fixed during verification

First regression: C08 258,469 cycles vs H2 258,532, B9 also different. Cause: Codex's refactor
`wire fill_word = selected[fr] && fw < rwords(fr)`. `rwords()` reads module state, not its argument, and a function
call in a continuous assignment is re-evaluated only when its arguments change, so in xsim the EPOCH zero-fill ended
early (synthesis would build the intended logic: a sim/synth mismatch). Fix: index `r_words[fr]` directly.
Bisection receipts `h2t4bisect_soc_*`. H2's own `w_valid` uses the same pattern; probe `probe_h2_wvalid.py` shows C08 is
identical with and without it (`h2t4_probe_h2_wvalid_*`), so H2 is not changed.

## Regression (`regress_h2t4.ps1`, commit 6d82475, all SIM)

| Suite | Result | Receipt (`v2/evidence/runs/`) |
|---|---|---|
| core4 (save/restore, mask, interleaved models) | 4/4 PASS; `--mutant` fails test_interleave as intended | h2t4_core4_20261218T114900Z_47a98b |
| core3 / core2 / core | PASS | h2t4_core3_..._1c3228, h2t4_core2_..._041b77, h2t4_core_..._d186c8 |
| div (200,000) / pmp (50,000) | 0 errors / 0 mismatches | h2t4_div_..._c80994, h2t4_pmp_..._1f6dc0 |
| directed 6/6 | PASS | h2t4_directed_20261218T115023Z_809d7e |
| soc C08 | PASS, 258,532 cycles, cycle-identical to H2 | h2t4_soc_20261218T115051Z_b9a69d |
| cert B9 | PASS, 668,298 cycles, identical to H2 | h2t4_cert_20261218T115134Z_90a975 |
| legacy, jobs | PASS | h2t4_legacy_..._86629e, h2t4_jobs_..._059403 |
| fw verilator, g1_flat, g1_gap | PASS (16/16 each) | h2t4_fw_..._334430, _cca502, _55fd24 |
| isa | random 30 programs 10,174 retired 0 mismatches; rc = 1 only from the 5 frozen H2 directed cases (div, divu, rem, remu, csrrw), as in H2T-2/3 | h2t4_isa_20261218T115954Z_6f421d |
| arch | 40 PASS / 15 NO_REFERENCE / 7 BUILD_FAIL, per-test identical to H2T-3 | h2t4_arch_20261218T123340Z_ac18d1 |
| arch split | PASS | h2t4_arch_20261218T123833Z_bc342b |

The FPGA build remains open.

## Formal

The [complete run](../../evidence/runs/h2t4_formal_20261218T135249Z_df209d/formal.log)
uses RTL at d7c999a. The [metadata](../../evidence/runs/h2t4_formal_20261218T135249Z_df209d/meta.json)
records the harness and RTL hashes. Depths below are SBY BMC frames.

| Task | Check | Depth | Result |
|---|---|---:|---|
| S1 | Non-idle context writes have no effect | 20 | PASS |
| S2 | Field widths, read-back and hold | 3 | PASS, arbitrary-state step |
| S3 | Masked EPOCH write stream and context | 3 | PASS, arbitrary-state step |
| S4 | Save, overwrite and restore all 32 words | 131 | PASS |
| S5 | All outputs vs H2T-3, SoC default CERT off | 32 | PASS |
| S5cert + cert_latency | All outputs vs H2T-3, CERT on | 24 each | PASS |
| mut_busy | Allow context writes while busy | 6 | Expected FAIL, S1 frame 4 |
| mut_mask | Ignore selection when issuing fill words | 10 | Expected FAIL, S3 frame 6 |

Earlier receipts retain setup errors, interrupted trials and timeouts. In particular, the
two-frame step checks and depth-130 round trip were extended to include the final sampled
assertions. The table uses only the complete run.

Run from the worktree in PowerShell. The script extracts the H2T-3 sequencer from Git, renames its
module, generates both mutants in the receipt and runs SBY tasks sequentially in LibreLane
(5600 MiB memory and swap combined). Pass task names after the script to run a subset.

```powershell
wsl -d Ubuntu-D -- bash /mnt/e/Codex/Fault_V2_Diamond/wt-h2t4f/v2/verify/formal/h2t4/run_h2t4_formal.sh
```

The [harness](../formal/h2t4/seq_formal.sv) uses the SoC sizes (NR=5, NL=8, W=16, XS=64,
P=1) and mutually exclusive config and command pulses. External memory is abstract. Read data
and write readiness are free inputs shared by both sides of each miter. A memory word changes
on an accepted write. The checks use synthesized two-state semantics, so the xsim sensitivity
issue above still needs simulation coverage.

The dot engine and ring checks are RTL throughout. S1–S4 allow arbitrary replies from the CERT
arithmetic unit. The sequencer still implements all 64 maxima and their access logic. S1 compares
the inputs to the arithmetic unit as well. For the runs
from reset, Yosys `setundef -zero -init` gives both sides the same zero values for otherwise
undefined bits and initial storage. Frame 0 applies synchronous reset. ABC BMC3 depths count
that frame and include a frame for the sampled assertion result. The miters use ABC sequential
correspondence before BMC and check the fill cursor stays below five.

S1 compares two sequencers. One receives all writes, the other suppresses context writes
outside S_IDLE, including S_ERR. The check compares all outputs, the FSM, inited and the
context, allowing both sides to advance a running command. S4 writes 32 arbitrary words,
snapshots the physical image, saves 32 status reads, overwrites all 32 words with fresh data,
then restores the reads. At cycle 129 every physical context field must match the snapshot.

S5 compares every output bit every cycle after reset, including inactive memory addresses and
data. Both copies receive identical inputs. Item 9 excludes config stores at word indices
0x80–0x98 and 0xC0–0xCF and status reads at 0x31 and 0xC0–0xCF. Legacy ring reads remain
in scope. The reference is `v2/rtl/h2t/fv2_seq.sv` at `2c88c9e`.

The CERT-enabled S5 check is compositional. At the same depth as the miter, `cert_latency`
checks the real unit with arbitrary starts, table writes and datapath inputs. Both sequencers
gate step with idle. Within this bound ready, idle, certified, contract_err, steps and class
stay zero after reset. The miter uses these values. The frame index feeds only the maximum
back to the unit, already free in the lemma, and the debug output is unused. The check ends
before a CERT result can return. The full two-unit miter and a retry with symbolic table
reads each timed out after 600 s during correspondence, before reporting any BMC frame.

S2 and S3 use three frames **without an initial reset constraint**. Each checks a transition from
arbitrary state. For S2, the status mux reads the current image with zero extension and hides
maxima outside idle. Each fault-free idle step without a command updates the addressed field
within its width and preserves every other field. Repeating the hold step gives read-back up
to the next write, command, fault or reset.

For S3, an EPOCH from idle or sticky error starts at ring 0, word 0. The geometry pipeline
registers cap × frame bytes divided by four. Every fill step checks that only selected,
in-range words issue, with zero data at base + index. A stall holds the cursor. Acceptance
increments the word, and a skipped or exhausted ring advances to the next ring or finishes.
These steps compose for any legal disjoint, aligned, non-wrapping geometry. Given eventual
write readiness and no reset or fault, every selected word is written once and all other words
are untouched. Mask zero selects all five. The checks also cover mask stability, selected
hi/slot_hi/rd_lo reset, unselected state retention and clearing maxima only for a selected
CERT input ring. There is no unconditional liveness claim.

### Formal rerun by Claude (2026-12-18)

`run_h2t4_formal.sh s1 mut_busy mut_mask s2 s3` with the container capped at 3,000 MiB (H2C routing was using 5.4 GB):
S1 PASS (179 s), S2 PASS, S3 PASS, mut_busy FAIL, mut_mask FAIL: same as Codex's run. Receipt `h2t4_formal_20261218T140221Z_5f1c2b`.
S2/S3 (task `localstep`) start from an unconstrained state (no `setundef -init`), so depth 3 is a one-step check from
any state. Second rerun, also capped at 3,000 MiB: S4 PASS (15 s), cert_latency PASS, S5cert PASS, S5 PASS (receipt `h2t4_formal_20261218T153018Z_c562fc`), so every
H2T-4 formal job is now reproduced by an independent run.
