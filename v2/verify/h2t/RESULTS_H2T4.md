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

Not done for H2T-4: formal properties for the context registers (H2T-3 formal covers PLIC/IO only), FPGA build.
