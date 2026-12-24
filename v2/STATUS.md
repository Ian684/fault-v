# Fault-V 2.0 STATUS

- **Updated:** 2026-12-24
- **Current gate:** G12, all rows closed: E54, E55 and E56 PASS; the last High bug is fixed (ADR-0038) and the fixed firmware has run on the board. Earlier gates: G8 PASS WITH DOCUMENTED SHORTFALLS (ADR-0023, G08_REPORT): board evidence measured on the PYNQ-Z2 on 2026-12-05; 100 MHz not met. G2–G7 PASS WITH DOCUMENTED SHORTFALLS (ADR-0017..0022). G10 PASS WITH DOCUMENTED SHORTFALLS (ADR-0030, 2026-12-12; board run of B10/B7/B6 primary cell done the same day, G10_REPORT §5.5, independently recomputed by the ecosystem; E49 equal-area layer added 2026-12-17). G9 PASS WITH DOCUMENTED SHORTFALLS (ADR-0033, 2026-12-17; sign-off so2 2026-12-14, ADR-0031; E41-E45 PASS; E45 workload power 42.2 mW active / 40.6 mW idle at 25 MHz from gate-level SAIF). E55 PASS (rc1 to rc5 local, 2.0.0 published). H2C (PRESILICON P5-P8) signed off and final 2026-12-23 (ADR-0039). E52/E53 WAIVED by the owner 2026-12-20 (out of closure scope).
- **Branch:** `main` on GitHub (Ian684/fault-v), `research/fault-v2-diamond` in the local checkout, based on baseline `78ac5da`. Local tag `baseline/fault-v1-diamond-20261203`. Published on 2026-12-23 with the owner's approval: `main` and the release `v2.0.0`. The folders of 1.0 are unchanged; the start page covers both versions. Gate reports that say "not pushed" describe their own date.
- **Working copy:** `E:/Codex/Fault_V2_Diamond/fault-v`. Data (`../data/*`) and venv (`../venv`) are outside the repo.
- **Toolchain:** RISC-V GCC, iverilog, yosys 0.33 + z3 (WSL Ubuntu-D); LibreLane image (yosys 0.62, SymbiYosys, ABC) for formal; Vivado 2022.2 xsim/synth. Spike not built (permission denied; the independent Python ISS is used instead).

## Acceptance matrix (`docs/acceptance/ACCEPTANCE.csv`, 64 rows)

| | PASS | PARTIAL | WAIVED | FAIL | BLOCKED | NOT_SUPPORTED | NOT_RUN |
|---|---|---|---|---|---|---|---|
| E (56) | 53 | 0 | 3 (E07, E52, E53, human) | 0 | 0 | 0 | 0 |
| R (8) | 4 | 0 | 0 | 0 | 0 | 4 | 0 |

All PASS rows are the project's own assessment. The owner approved the E50 audit, which an AI tool prepared; no third party has reviewed them.

## After 2.0.0: optional extensions P9 (2026-12-24)

- **All seven pass their criteria** (ADR-0041): FreeRTOS, clock gating, self test and scan compression, CLIC, debug support, S-mode with Sv32, pipelined core. Overview: `p9/README.md`. Each is a version of its own; H2T, H2C and 2.0.0 are unchanged.
- **FPGA, out of context:** debug support fits at 62.5 MHz; S-mode, the pipelined core and CLIC do not (EV-P9-FPGA). No bitstream, no board run.
- **On GitHub:** `main` since 2026-12-24 (8c872b8, owner's approval). Not part of the release `v2.0.0`.

## Close-out (2026-12-23, evening)

- **Fixed firmware on the board: PASS** (BOARD_MEASURED, `fw2_board_20261223T082339Z_8195cc`). 33 of 33 jobs on each approved target. A trained model ran past 2^32 samples in one stream, all outputs right.
- **LAB04 audited: agrees with the ecosystem** (SIM, `lab04_audit_20261223T082531Z_f8c20b`, ADR-0040). CV32E40P + XPULP / B10 on the primary cell: 6.364× [6.363, 6.364]; B10 faster in 11 of 12 comparisons. Not faster: B5 on gap hop 32 (1.001×). The three modes of the 1.0 chip, outside LAB04: 12 of 12.
- **Board runs of B0 to B5:** The ecosystem's board runs of B0 to B5 are audited: 720 of 720 equal the simulation (BOARD_MEASURED, EV-LAB04-BOARD, commit ca9d6b4 there).
- **Open:** nothing that blocks a gate.

## Earlier the same day (2026-12-23, H2C sign-off and closing)

- **Final report:** `FINAL_REPORT.md`. Engineering ENGINEERING_COMPLETE with three rows waived by the owner (not passes; E07 missed its target), research RESEARCH_NOT_SUPPORTED, stretch 6 of 13 met, eligibility UNKNOWN. Limits: `docs/datasheet/LIMITS.md`.
- **Original 1.0 CNN on 2.0:** 11,304 to 852 cycles, same outputs (SIM, `benchmarks/cnn10/README.md`).
- **H2C core so3 PASS** (25 MHz, TT, 59 checks, setup +10.66, hold +0.196 ns; `p5_h2c_signoff_so3_20261222T142706Z_782b713`). so2 failed and is kept.
- **Caravel wrapper ws3 PASS** (setup +10.48, hold +0.197 ns; `p5_h2c_signoff_ws3_20261222T222343Z_3082211`). ws1 (pins without a via) and ws2 (supply rings not connected) failed and are kept.
- **Precheck:** 13 pass, with `oeb` since 2026-12-23 (`p5_h2c_precheck_cvc_20261223T001512Z_99eea7`); FAIL: klayout_beol, openram_sram_check, both because of the OpenRAM macros, which the shuttle no longer accepts. This layout cannot be submitted as it is.
- **Electrical rule check** (CVC): no finding once the outputs of the black-boxed SRAMs are declared as driven; controls found.
- **Magic rule check** of ws3 (optional in the precheck): FAIL with 2 markers, both beside the PDK's abstract of an SRAM; 0 with the SRAM as drawn, 0 for the latch-up tap distances, controls found (`p5_h2c_magic_drc_20261223T003305Z_aeb65d`).
- **Gate-level runs with delays:** H2C so3 passes at TT, FF and SS. The H2 runs of 2026-12-17 had no wire delays (xsim ignores them without a message); repeated, same result.
- **Formal:** RTL = synthesis = routed core = wrapper. **Power, IR, EM** with a gate-level speech run. **ATPG** 99.33 % (scan is not in the layout).
- **Firmware counter fixed** (ADR-0038, 161d78a and adf656b): right for every model shape the compiler accepts, 49 of 49 regression tests as expected (SIM). Board run: see above. The second change alters no existing firmware image. Both target manifests issued again at adf656b.
- **H2C is final** (ADR-0039): layout as a finished study, pin map and pad modes approved, local tag `h2c-so3-ws3-20261223`, archive in `E:/Codex/Fault_V2_Diamond/release/h2c-so3-ws3/`.

## Earlier (2026-12-06, PARTIAL fixes + competitions)

- **E02 PASS:** doctor re-run (`evidence/doctor/doctor_20261205.json`) with branch/HEAD/dirty/worktree probes and OpenSTA 3.1; Spike honestly MISSING.
- **E05 PASS:** human direction approval was already recorded in ADR-0008 (2026-12-03); matrix synced.
- **E08 PASS:** overflow/tie goldens (`evidence/g1/goldens_ovf_tie/`): 2,830 RQNT8 vectors, 0 mismatches across oracle.py / stream_sim.py / fv2_ref.c, 3 negative controls detected, argmax ties 11/11, worst-case |acc| <= 2.62M (>= 9.68 bits int32 headroom).
- **E03 PASS (human decision 2026-12-06):** rules of 金矽獎 27, 育秀盃 24 and 創意與智慧科技 2027 cross-checked (`docs/competition_rules_27th.md`). 1.0 placed 2nd + 最佳創新實作 at ICQI 2026. Human decision: 2.0 enters all three; organizer inquiries drafted (`docs/organizer_inquiry_draft.md`) for the human to send.
- **E01 PASS:** per-file SHA256 of the whole W24/W25/W26 workspace (90,995 entries, 409.2 GB); 33 WSL symlinks resolved via WSL (1 dangling, recorded).
- **E07 WAIVED** by the user (2026-12-06): INT8 drop 3.5 pp stays a reported negative result. **E04 PASS** (2026-12-06): the user downloaded 6 paywalled papers; full-text pass 2 + 3 patents moved the novelty claim to checked state validity + bit-exact evidence (hardware state reuse itself is prior art: SOMA, TCN-CUTIE; bound-based argmax stopping is prior art: TA, WAND). **E20 PASS** (2026-12-06): riscv-formal 42 PASS (bounded), MUL family inconclusive -> SIM differential, 21/21 non-vacuity, mutants caught; E09, E10, E13 moved to G10.
- **育秀盃 package:** draft in `docs/competition/yushow24/` (proposal HTML/PDF), deadline 2026-12-31 23:59.
- **G10 (2026-12-09):** stage-1 registration committed before any G10 measurement: ADR-0024, `benchmarks/g10/registry.json`, hash-locked `benchmarks/g10/analyze.py`. B6/B7/B8/B9 firmware still to build (tune-only exactness gate, then stage-2 freeze).
- **G10 (2026-12-12): PASS WITH DOCUMENTED SHORTFALLS (ADR-0030, G10_REPORT).** Frozen run 1,992 records (OK 1,356 all exact, ERROR 0, MISMATCH 0; 8 named reruns, ADR-0028 §8). R01 SUPPORTED (B6/B10 34.5×), R05 SUPPORTED (MAC −96%); R02 NOT_SUPPORTED (0.98×), R03 NOT_SUPPORTED (B7/B10 1.10×), R04 NOT_SUPPORTED (util 89.9% but engine larger than A0). Shortfalls: board run covers the B10/B7/B6 primary cell only (§5.5; corrected 2026-12-17, this line said NOT_RUN); equal-area comparison added 2026-12-17 (E49 PASS: per-area geomean ahead of B4/B5P/B5, but behind CV32E40P on some small-hop GAP cells).
- **G9 (2026-12-17): PASS WITH DOCUMENTED SHORTFALLS (ADR-0033, G09_REPORT).** H2 impl p860x590k5r, sign-off so2 (2026-12-14, ADR-0031, EV-G9-SO2): 3-RC TT 25 MHz STA clean (setup +8.40 ns, hold +0.137 ns), KLayout DRC 0, antenna 0, LVS 0 (negative control 43), IR 0.585 mV (0.612 mV with workload activity), EM ≤ 20.2%, density 0 failed windows, BEOL fill DRC 0. GDS sha256 78b6d0f9…, netlist da1173e0…. E41-E45 PASS. Shortfalls: TT only (SS fails at 25 MHz, FF hold +0.0018 ns; repair on H2T), 50 MHz not met, SRAM TT-only liberty with per-clock power, 8 marginal max-cap pins in OpenROAD STA, no silicon. History: `asic/h2/G9_ROUTING_HANDOVER.md`.
- **H2T board target (2026-12-19): fv2-pynq-h2t-k4_62 APPROVED (ADR-0035, manifest v2 at 0404403).** H2T on the PYNQ-Z2 at 62.5 MHz, BOARD_MEASURED: speech test 12,000 windows and 30-minute stress 1,398,000 windows, both 0 mismatches against the oracle; C08 CRC 380d3327 and the interrupt self-test (0x600D0007, halt 9) equal to SIM. Second, opt-in target; fv2-pynq-k4_75 stays the default. Evidence `evidence/h2t_board/board/`. Not done: restoring the 1.0 demo overlay (owner: not needed).

## Earlier (2026-12-05, G8: FPGA board)

**Board boundary** (ADR-0023, G08_REPORT): PS7 → AXI-Lite → `fv2_board_impl` (never-stalling register map, boot port, 512/256-word FIFOs, hardware CRC/count/consumed receipts, ID/CAND/PARAMS). Every candidate uses the same boundary; only the cell generics differ.

**Timing fix:** two opt-in `fault_v_soc` parameters (default 0; 1.0 regression byte-identical to G7).
- `CPU_REQ_REG`: a one-entry slice on the CPU data request, with the region-lock flags computed at capture.
- `CPU_REQ_DEC`: the CPU target decode also computed at capture.
- Both are exact. The cost is +3.2% (fault9) / +4.8% (speech BUSY_TOUCH) cycles per hop.
- Checks: 1.0 regression on REG and on REG+DEC all PASS; mutants g11 and g12 detected; SoC/board testbenches exact on every hop.

**Sweep (ROUTED, xc7z020, Vivado 2022.2):**
- 50 MHz: K1 (1.0), K2 (C02), K3 (REG) and K4 (REG+DEC) all clean (WNS/WHS ≥ 0, DRC 0, 0 unconstrained, util ≤ 21.4%) → **E37 PASS**.
- 76.923 MHz: only K4 passes (+0.302 ns).
- 100 MHz: none passes (K4 −1.588 ns); the advanced challenge is not met.

**Board:**
- BOARD_MEASURED on one PYNQ-Z2: K2_50, K3_50 and K4_75 each 12,000 held-out windows, 0 logit / 0 class mismatches against the PC-side oracle → **E36, E38, E40 PASS**.
- 30-min K4_75 stress: 1,801.8 s, 710 reset-boot-stream segments, 1,420,000 windows (12,000 distinct, 1,408,000 replays), 0 mismatches; v1.0 demo live stress 20/20 → **E39 PASS**.
- The first board run FAILED: the host wrote registers with `struct.pack_into`, which became 5 AXI writes per store (wrapper ignores WSTRB). Fixed with numpy MMIO + a self-check; failed receipts kept (ADR-0023 §8).
- Board cycles per hop are host-bound (~1.2 ms/hop) and not reported as performance. The board has no RTC.
- **Open on the board (user):** remove `/etc/sudoers.d/fv2` and the `fv2board` key from `~/.ssh/authorized_keys`.

**Mistakes found and recorded (G08_REPORT §6):**
- Vivado block-design start failures, including one caused by my own overlapping xsim and a stray scratch xsim.
- The held-out stream briefly written inside the repo (never committed).
- Build-time source hashes of 11 pre-DEC builds overwritten by a later collect run. `collect.py` is fixed; those rows are marked invalid and none of them is bundled.

## Earlier (2026-12-05, G6 + G7)

**G6: certified head** (ADR-0021, G06_REPORT).
- Built as a verified option, with U computed in hardware. A soundness gap in the C2 tamper claim was found and fixed.
- Checker: 430/430 genuine certificates accepted and 5,043/5,043 attacks rejected.
- E31 formal is bounded: the SMALL instance is clean past one complete transaction (pair to frame 83, class to frame 63). The reduced-domain exhaustive RTL oracle passes and matches an independent brute-force count.
- Built with CERT_EN=0 and the ALWAYS_FULL policy. H-C is NOT_SUPPORTED: even with perfect hindsight the gain is < 0.5%.
- Found and fixed:
  - an xsim enumeration-decode bug in the first exhaustive testbench (that run did not cover its domain);
  - a sequencer mutant (s9) that survived until the tests checked the abort with a sentinel.

**G7: 2.0 SoC** (ADR-0022, G07_REPORT).
- `fault_v_soc` = 1.0 SoC + fv2_seq + shared memory regions, frozen as ABI v1. Compiler `tools/fv2c.py` with a RAM plan and hard rejections.
- 1.0 regression: 744 runs PASS with byte-identical CSVs.
- New campaign: 12,460 cases / 1,670,320 checks, 0 mismatches.
- Mutants: 10/10 SoC and compiler mutants detected.
- DSE: 13 configurations registered, 9 valid. The default C02 needs 8.0× fewer cycles per fault9 hop than 1.0 (9.3× less time, OOC estimate). The cost is +4.1k LUT.
- No configuration meets 10 ns. The limit is the 1.0 CPU→memory path, which is G8 work.

## Earlier (2026-12-04, G5)

- **Hardware streaming state (`rtl/state/fv2_seq.sv`):** ring table + layer table + proven ring checks (`fv2_ring_chk`) + engine2. 6 CPU commands per hop instead of 43 descriptors. Invariant I + EPOCH zero-fill replace per-slot tags (`spec/theorem_R.md`).
- **Exactness:** 35,988 checks over 270 hops against a full-recompute oracle, 0 mismatches. Covers both models, P=1/4, W=9/10/16, a mid-stream epoch, a reset, every error cause and an undersized ring. Lemma W proven for W=6 and 8. Engine2 formal P1-P9 at depth 36. 8/8 seq, 7/7 engine and 4 formal mutants killed.
- **Bugs fixed:** config decode, W-bit wrap compare (found only at W=9), an unexplained compare mis-evaluation (removed by the proven module).
- **Timing:** G4's engine timing hid the validation path; now staged. All blocks meet 10 ns OOC (sequencer +0.04 ns).
- **G4 corrections:** speech hop is 256, not 128; D1/D2 timing.

## Earlier (2026-12-04, G4)

- **Host CPU pipelined:** `rtl/v1_zmmul_p`, ~56 -> ~90 MHz OOC, at +1.6% B1 cycles. It now beats PicoRV32 per window at each core's own clock: 3.11 vs 4.10 ms GAP, 4.04 vs 6.25 ms flat. All differential tests, regressions and mutants pass.
- **New engine `fv2_dot_engine2`:** bias table + RQNT8 + ReLU + int8 pack fused in; P=1 is D1, P=4 is D2.
  - Bit-exact on 2 frozen models plus a 1,174-word extreme set; 7/7 mutants killed.
  - Primary model, per frozen hop of 256: 14.3k cycles (D1) / 3.9k cycles (D2) (first draft used hop 128; corrected in G5).
  - D1 chosen; P stays a G7 design-space knob.
  - One RTL bug found and fixed (P=4 queue index did not wrap).

## Earlier (2026-12-04, G2/G3)

- **Engine formal (G2):** P1–P8 (incl. error, abort, latching, one done per accept) PASS at BMC depth 40 in both feed modes (SymbiYosys + ABC); 3/3 new mutants fail exactly their target property. z3 ran out of memory, which is why the engine changed. PDR found a counter-wrap bug in the harness (fixed); the unbounded proof is inconclusive, so no unbounded claim is made.
- **CPU (G3):** Zmmul core vs independent ISS: 0 mismatches (10,174 retired), 10/10 directed cases; 1.0 regression suite on Zmmul all PASS, with stream CSVs byte-identical to 1.0.
- **CPU comparison (ADR-0018):**
  - B1 (custom ISA) is 2.9–3.3× faster than B3 (Zmmul plain C).
  - PicoRV32 at its own OOC Fmax (~148 MHz vs ~56 MHz) matches the 1.0 core per window. This negative finding means the 2.0 claim must rest on the state engine and feed.
- **Known gaps:**
  - E20: no RVFI/formal for the CPU.
  - E13: no SoC roofline doc.
  - E15: tag wrap waits for G5.
  - Speech primary INT8 drop 3.5 pp, which misses the target (G1).
  - Paderborn generalization is weak.
  - B2 not measured.

## History (older entries below are kept as written at the time)

## G0 data (2026-12-03)

All results are SIM / op-count estimates on the CWRU tune split. Evidence: g0_pilot_20261203T074141Z_33948b0c.

- **Exactness:** streaming engine vs oracle 6,612 / 6,612 windows at hop 128, plus 2,279 spot-checked at other hops and 153 edge cases. Certificate mismatches: 0. RTL certifier: 9,619 steps, 0 errors, 6/6 mutants caught. Reduced exhaustive check: 5.9 M states, 0 unsound.
- **Speedups at hop 128:**
  - B7/B6 (reuse): 4.96×.
  - B9/B7 (reuse + certified head):
    - 1.102 at op weight 1
    - 1.023 at op weight 2
    - about 1.13 if the bound updates overlap in hardware
  - B8/B6 (certified head alone): 1.02.
  - H-P: INT4 head cost 1.42× on the Fault-V datapath, so not supported.
- **Accuracy:** 100% on tune. The dataset is too easy and does not represent the target workload.

## Blocked / missing

- Toolchain: RISC-V GCC, Spike, Verilator and an SMT solver are missing. Formal verification is blocked, and G1/G3 need these tools.
- Literature: no full text has been read yet. Two leads named in the spec were not found.
- Competition: the AI-use rule is not on the public pages, and eligibility needs confirmation. Both need a human to contact the organizer.

## Second batch (direction (a), 2026-12-03)
- CWRU fault9 (cross-load) and Speech Commands kws10 (speaker split, 0 overlap): all oracle spot checks exact, 0 certificate mismatches.
- Deployable B9/B7 on non-trivial tasks: 0.68-1.04 (needs >= 1.20). GAP head on fault9: INT8 92.8% vs flat 90.0% and 1.73x cheaper than flat B7.
- Speech INT8 PTQ loses 14-18 pp (needs QAT in G1).
- Local only: nothing pushed (user rule 2026-12-03).

## Alt-1 G0 (human chose Alt-1, 2026-12-03) - ADR-0008
- Fault-V 1.0 feed measured: 7.01 cyc/group (0.57 MAC/cycle). New engine microprototype: 1.01-1.02 cyc/group (98-99%), 0 errors, 540 LUT vs 1,015 (no validation logic yet).
- HW-state vs SW-state (theoretical): >= 1.2x only for small hops with GAP heads (1.23-1.42 nominal); otherwise <= 1.13.
- Verdict: CONDITIONAL GO, pending human approval; R03 INDETERMINATE.

## G1 first batch (2026-12-03)
- Exporter tap-order bug found and fixed (ADR-0009). All 12 models re-exported. Export check 12/12 PASS; native C 12/12 bit-exact.
- 1.0 regressions reproduced cycle-identical (744 runs).
- B1 firmware measured on the 1.0 RTL (hop 128, cycles per window):
  - GAP: B7-SW 276,487; B6 1,946,377.
  - flat: B7-SW 358,877; B6 2,033,079.
  - The cost model underestimated the 1.0 control overhead by about 3.2x.

## Needs a human decision

1. G1 freeze proposal (G01_REPORT §6). Recommended: Speech kws10 as the primary domain, hop 128 = 16 ms; CWRU fault9 as the secondary domain; improve the speech model on tune before freezing.
2. Written confirmation from the organizer on competition rules (AI use, same-work rule, public GitHub and anonymity).
3. GitHub: user said do not push (2026-12-03); everything stays local.

## Next tasks (not tied to the direction decision)

- Install the missing toolchain (needed by any direction).
- Speech INT8: QAT / input scaling (G1 model work, needed by any direction).
- After the direction is chosen: a new novelty search for that direction (full text, IEEE Xplore hardware streaming accelerators), re-register the hypotheses, then G1.
- ADR-0005 (serial certifier) is moot under NO_GO and only kept for the record.

**Critical path:** the human decision on direction, then the harder-data pilot, then G0 GO/NO_GO. The internal plan has core prior-art review and the prototype done by 12/20.
