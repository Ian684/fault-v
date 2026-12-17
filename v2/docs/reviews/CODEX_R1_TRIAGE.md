# Codex review round 1: triage (2026-12-12)

Six read-only reviews by Codex CLI (gpt-6.2-sol, reasoning medium, `--sandbox read-only`). They are an AI second opinion,
not evidence and not the human independent review of E50. Prompts and raw outputs are in `codex_r1/` (t1..t6).
77 findings. Each one is marked:

- **CONFIRMED**: Claude read the code or data and the finding holds.
- **FIXED**: confirmed and corrected; the commit is named.
- **PLANNED**: confirmed or plausible; the action is named below.
- **NEEDS DECISION**: the fix touches an ecosystem-pinned path.
- **UNVERIFIED**: not checked yet. It is not used as a fact anywhere.

## t3 G10 analysis and report (11)

| # | Finding | Status |
|---|---|---|
| 1 | 330 REJECTED_CAPACITY attributed to the 1.0 SoC / external cores; all are 2.0 cells | CONFIRMED, FIXED fb023a5 (also raised by the ecosystem) |
| 2 | `improved()` is stricter than ADR-0024 §7. The code uses CI lower bound > threshold, the ADR uses median ≥ threshold and CI excludes 1 | CONFIRMED. Under both rules R01-R05 give identical verdicts on the frozen numbers (R01 CI [34.40, 34.63]; R02 and R03 fail both). The ecosystem's recomputation from the ADR text also matched. analyze.py is hash-locked, so the deviation is recorded in the ADR-0030 addendum and the code is not changed |
| 3 | The verdict ignores failed pairs, the exactness blocker and missing secondary reporting | CONFIRMED in the code. Frozen run: 0 exact failures, 30/30 primary units OK, so no effect. Recorded with #2 |
| 4 | E46/E47 explanations overstate what summary.json contains | FIXED (codex/r1-docs) |
| 5 | The speech stream is 8 kHz, so hop 256 is 32 ms, not 16 ms | CONFIRMED (`models/speech_pilot/data.py` FS = 8000, ADR-0024 §3). FIXED in this commit: 0.73 %, not 1.5 % |
| 6 | 34.5× omits the different input-copy boundaries of B6 and B10 | FIXED (codex/r1-docs) |
| 7 | Cross-platform ratios need their measurement boundaries | FIXED (codex/r1-docs) |
| 8 | The bit-exact claim exceeds the output checked on certified B8/B9 hops (placeholder logits) | CONFIRMED, FIXED in this commit (G10_REPORT §5.4, CLAIM_EVIDENCE_MAP C2) |
| 9 | l4_cold.py accepts any OUT at the derived cycle | FIXED (codex/r1-docs) |
| 10 | "All" geometric means are over the 16 or 15 cells with data | FIXED (codex/r1-docs) |
| 11 | c4ad565 called the stage-2 freeze commit | FIXED (codex/r1-docs) |

## t5 claims, Q&A bank and the 育秀盃 draft (16)

| # | Finding | Status |
|---|---|---|
| 1 | The draft describes per-slot tags that the hardware does not have | CONFIRMED. A known owner correction (memory: no per-slot tags); PLANNED for the draft before submission (12/31) |
| 2 | The 8× result is assigned to the wrong workload and evidence class | PLANNED (draft) |
| 3 | The exactness claim on certified hops | FIXED (codex/r1-docs) |
| 4 | 16 ms hop budget is off by 2× | CONFIRMED, FIXED in this commit (report, C7); poster PLANNED |
| 5-8, 10-14 | Coverage counts, utilization conditions, who moves data, demo wording, timing boundary, bootstrap denominator, class blur, old-work comparison, evidence rule | PLANNED (draft and documents); UNVERIFIED item by item |
| 9 | E51 "byte-identical" overstated (regenerated files match up to line ends) | CONFIRMED, FIXED in this commit (QA_BANK Q14) |
| 15 | SOMA upgraded to fabricated silicon | PLANNED (check the E04 review text) |
| 16 | STATUS.md and INDEX.md summaries are stale | FIXED (codex/r1-docs) |

## t2 G9 signoff scripts (14) and t6 tools (11)

The main point holds (CONFIRMED by reading `run_signoff.sh`, `run_fill.sh` and `prepare_post.py`). The H2 chain judges
only each tool's exit status. H1 had a verdict evaluator (`closure_c/scripts/write_h1_closure_result.py`) that required the
metrics: DRC 0, antenna 0, LVS 0 with the negative control > 0, all STA violation counts 0 on every corner, density true,
BEOL RDB 0 items over > 50 categories, input ODB hash = routed ODB.

PLANNED before the real G9 signoff (this is a G9 blocker): a signoff verdict evaluator, a clean-input gate in
prepare_post, fill reuse only on a hash-matched completed manifest, exit codes that propagate, and identity_manifest
hashing config_route.json, state_route.json and the routed ODB.
Covered findings: t2 #1-5, 8, 9, 11, 14; t6 #1, 3, 4, 9.

- t2 #6 (run_h2.sh stale state): FIXED (codex/r1-scripts).
- t2 #7 (IR method narrower than H1's closure): CONFIRMED. FIXED 2026-12-17: EM audit (E43), and IR/EM rerun with workload activity from the so2 gate-level SAIF (E45; SRAM load from the TT liberty, which is per clock).
- t2 #10 (FV2_ASIC_ROOT mixing): FIXED (codex/r1-scripts).
- t2 #12, t6 #2, t6 #6 (SDC walker shared endpoints, reset fork, alias loads): FIXED (codex/r1-scripts).
- t2 #13 (repair scripts abort on already-clean fill): FIXED (codex/r1-scripts).
- t6 #5 (E51 depends on the original tree for soc.log): CONFIRMED. FIXED 2026-12-17 (4e3dfd5): l4_cold.py reads the committed
  extract evidence/g10/l4_outs.json (894 records, soc.log sha256 each); regenerated l4_cold.json byte-identical.
- t6 #7, #8 (LVS view checks narrower than stated): CONFIRMED as test gaps, VERIFIED on so2 2026-12-17 with the independent
  `asic/h2/signoff/verify_core_lvs_view.py` (evidence/g9/so2/verify_core_lvs_view.json): #8 all 162 reachable non-SRAM cells
  identical in geometry, labels and child-instance lists (good and bad view), none dropped; #7 the bad view moves din0[0]
  by exactly 2 um, the moved met4 rectangle lies outside the source macro metal, and the bad-view LVS fails (43 errors,
  24 unmatched pins). No defect in the so2 views; the verifier runs as an extra step for later views.
- t6 #10 (no true pre-fill baseline): CONFIRMED, minor.
- t6 #11: same as t5 #9, FIXED.

## t4 sequencer / SoC RTL (10): ecosystem-pinned, report only

| # | Finding | Status |
|---|---|---|
| 1 | A CERT head with H ≠ CH (16) deadlocks in S_CDRAIN | CONFIRMED (`fv2_seq.sv` c_step/S_CDRAIN; fv2c does not check H == CH). Latent: every built CERT model has H = 16 |
| 2 | 8-bit `r_fb` and `l_s` silently truncate a frame size ≥ 256 or hop/S ≥ 256 | CONFIRMED (fv2c has no guard). Latent: no registered model reaches 256 |
| 3 | A byte store to 0x2000_1400 errors but still issues the command | CONFIRMED (`fv2_mmio.sv`: rsp_err is set, the dispatch is not gated). Latent: H2 halts on that error; neither repo issues byte MMIO |
| 4-8, 10 | cancel lost at the CERT->FC2 edge, config write lost while busy, CERT fallback flag after EPOCH, out-of-map engine address, X on partially configured entries, CERT offsets acked on non-CERT builds | CONFIRMED by code reading (Claude, 2026-12-13): #4 fallback enters S_DENSE, which is not in `cancel_ok`, and cancel is a 1-cycle pulse; #5 MMIO acks every write below 0x400, the sequencer takes `cfg_we` only in IDLE/ERR; #6 neither `fail()` nor EPOCH clears `fb_pending`, so the next DENSE_BUF completion sets cs_logits/cs_valid; #7 the SoC instantiates fv2_seq with AW=13 (ABI 14 bits) and engine words >= 5120 decode to a non-existent scratchpad bank 2 while e_w_ready stays 1; #8 reset clears only l_valid/l_cout, f0 sets l_valid, the address/group fields are not reset (X in 4-state sim, arbitrary in silicon); #10 MMIO decodes 0x408/0x40C on every build and acks them. All latent: no built model, fv2c output or firmware takes these paths. RTL fixes and directed tests go with H2T (H4). Ecosystem (reported 2026-12-13, not verified here): only #7 and #8 are reachable from its software, via a caller-supplied list to FaultOS fv_os_seq_init; f40317c rejects such lists before any MMIO write, d39dc97 reran OS03 on f7272017 RTL (receipt k7-v2-os-seq-20261213T121106Z-4cd8e260); #5 and #10 are documented in its header. Pin unchanged. (A Codex directed-test task was stopped twice by the OpenAI content filter.) |
| 9 | ALIGN-failing model accepted | FIXED in fv2c (see below); the RTL ALIGN check itself is correct |

**2026-12-17 (Claude, checked against `rtl/h2t/` after the H2T-1 merge 90032da):** #3-#8 and #10 are FIXED in the H2T core, not in H2 (H2 stays frozen by design). #4 cancel accepted in S_DENSE with FC2 fallback pending; #5 busy config store returns an error with no write pulse; #6 fail() and EPOCH clear fb_pending; #7 14-bit engine words with the 5120-word limit and bus_err; #8 all 19 layer fields reset; #10 +0x408/+0x40C unmapped without SEQ_CERT (all in `rtl/h2t/README.md` and `spec/h2t_arch.md` v0.3.3 section 2). #3: in trap mode the byte store faults in ST_MEM_CHECK before dispatch; halt mode keeps the H2-compatible behaviour (owner decision 2026-12-17). Directed coverage: H2T-0 directed 6/6 and H2T-1 11/11 (`verify/h2t/RESULTS_H2T1.md`); Claude reran H2T-0 directed 6/6 before the merge.

#1, #2, #9: FIXED in fv2c by owner decision (2026-12-12). fv2c now rejects these, with tests in
`verify/tools/test_fv2c_guards.py`:
- CERT with H != 16;
- frame bytes or any layer field that does not fit its sequencer width (k 16, s 8, cout 11, g 11 bits, frame bytes 8);
- a conv0 stride that is not a multiple of 4 (ALIGN).

Regression, old vs new fv2c: 63 model JSONs x 9 hops x P in {1, 4} x cert in {none, 0, 1} = 3,402 cases. The 1,196
accepted cases are byte-identical (info and memory image), and 0 cases are newly rejected. The ecosystem's FaultCC
rejects the same cases (72d2c10). The RTL fixes stay with H2T (H4).

## t1 H2T spec v0.2.3 (15)

The following are CONFIRMED or plausible and PLANNED for spec v0.3, which is discussed with the ecosystem before it is
written:

- #3: the memory map omits the 1.0 DMA (0x2000_0300) and accelerator (0x2000_0400) job-register windows. CONFIRMED:
  `fault_v_dma.sv`, `fault_v_accelerator.sv`.
- #2: the latency bound omits a blocking UART TX store.
- #5: the gateway description lets a pending request disappear.
- #6: done_pending on the busy edge misses RELEASE and no-work RUN.
- #7: menvcfg/menvcfgh.
- #8: CLINT/PLIC misalignment has two outcomes.
- #9: identical H2 fault behaviour versus precise MMIO rejection: the same root as t4 #3.
- #10: source 8 has no defined path.
- #11: stream IRQ level and acknowledge.
- #12: reset of the new device state.
- #13: fetch permissions per region.
- #14: no interrupt encoding in the trap debug outputs.
- #15: PMP first-match wording.

Disputed or open:

- #1: halt-on-trap at reset is non-standard. This is intended: it was agreed with the ecosystem so that H2 binaries end
  on ebreak. The spec will state the cost: firmware that forgets `csrci 0x7C0, 1` never takes an interrupt.
- #4: whether the PLIC claim applies the threshold. Resolved: keep "applies". The ecosystem checked the pinned Spike
  `riscv/plic.cc`: `context_best_pending()` serves both MEIP and `context_claim()` and returns 0 when the best priority
  <= threshold, citing PLIC spec 1.0.0 §6. Codex's finding is rejected.

All other t1 items above are written into spec v0.3 (see its change note). #9 follows the ecosystem's request: halt
mode stays bit-identical to H2, including the byte-store dispatch.
