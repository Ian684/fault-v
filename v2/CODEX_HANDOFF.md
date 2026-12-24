# Fault-V 2.0 handoff (for Codex or another agent)

Last updated: 2026-12-24 06:15, by Claude (2.0.0 published; P9 extensions: all seven done, on GitHub `main` since 8c872b8). Update it at every milestone.

## Update 2026-12-23 20:00: P9 extensions (latest, read this first)
- 2.0.0 is published (`main` and the release `v2.0.0`). The owner then asked for all seven optional extensions of P9. Rules and pass criteria: ADR-0041, written before the work. Everything goes into `p9/<item>/`;
  `rtl/`, H2T, H2C and the release do not change. Commits stay local: ask the owner before a push, a release or a board run.
- **FreeRTOS: done, PASS in simulation** (EV-P9-RTOS, `p9/freertos/README.md`).
- **Clock gating: done, PASS before placement** (EV-P9-CG, `p9/clockgate/README.md`). `all.sh` = synthesis, timing, two proofs; `gls.py` = gate-level run; `collect.py` = power and receipt. Trap: after `dfflegalize` use `opt -nosdff`.
  A plain `opt` puts the sync reset back into the flop, and `clockgate` of yosys 0.62 then stops the clock during reset. The proof found it (11 flops).
- **LBIST and scan compression: done, PASS before placement** (EV-P9-LBIST, `p9/lbist/README.md`). `run.py` = everything, 12 minutes.
- **CLIC: done, PASS in simulation** (EV-P9-CLIC, `p9/clic/README.md`). First `python -B v2/p9/regress.py clic` (16 H2T suites, 10 minutes), then `python -B v2/p9/clic/run.py` (5 minutes). Same order for the next variants.
  `arch` and `isa` end with an error on H2T itself, so `regress.py` compares every single result with `p9/h2t_reference.json`.
- **Debug support: done, PASS in simulation** (EV-P9-DEBUG, `p9/debug/README.md`). `regress.py debug`, then `debug/run.py` (15 minutes). It needs OpenOCD and GDB under `~/fv2_tools/p9_openocd` and `p9_gdb` in WSL.
- **S-mode with Sv32: done, PASS in simulation** (EV-P9-SMODE, `p9/smode/README.md`). `regress.py smode`, then `smode/run.py` (7 minutes). It needs the riscv-arch-test checkout in WSL and the Spike of the ecosystem (read only).
- **Pipelined core: done, PASS** (EV-P9-PIPE, `p9/pipeline/README.md`). The head of `pipeline/run.py` lists what has to run before it (H2T suites, riscv-formal, firmware on H2T). `core`, `core3` and `legacy` cannot pass on it: they expect the cycle numbers of H2T.
- **FPGA, out of context: done** (EV-P9-FPGA, `p9/fpga_ooc.py`, 15 minutes). CLIC misses 62.5 MHz by 6.27 ns: the priority comparison needs a register behind it.
- **All seven items are done.** Overview: `p9/README.md`. On GitHub `main` since 2026-12-24 (8c872b8, owner's approval; no new release). Left, with the owner: a board run of any of the versions.
  Tell the ecosystem before a variant with CLIC, debug or S-mode goes into an FPGA build.

## Update 2026-12-23 evening
- **Board run of the fixed firmware: done, PASS** (`evidence/runs/fw2_board_20261223T082339Z_8195cc/`, EV-FW2-BOARD, last section of ADR-0038). How to repeat it: `verify/fw2_board/README.md`. Every new run on the board needs the owner's approval.
  The manifests were not issued again: hardware, bitstream and firmware did not change.
- **LAB04 audited** (`evidence/runs/lab04_audit_20261223T082531Z_f8c20b/`, ADR-0040): `benchmarks/lab04_audit/audit.py run` agrees with the ecosystem's run `lab04-registered-20261223T052023Z-6eee3e7a` (commit 7aa3ad8), and `extension.py simulation` with `lab04-own-run-20261223T054522Z-846c5892` (commit 72af93b). The ecosystem's board runs of B0 to B5 are audited: 720 of 720 equal the simulation (BOARD_MEASURED, EV-LAB04-BOARD, commit ca9d6b4 there). This came after rc5.
- **H2C identity** (EV-P5-H2C-IDENTITY): answers findings 1 and 2 of the ecosystem's ADR 0056.
- **Open:** nothing that blocks a gate. The ecosystem pins firmware commit adf656b itself.
- rc5 receipt: EV-G12-RC5.

## Update 2026-12-23 final
- The owner answered the open questions on 2026-12-23: firmware fix yes, H2C stays as it is and is final, install cvc and run the OEB check, pin map approved.
- **Firmware** (ADR-0038): two changes in `runtime/fw2/fv2_main.c`, 161d78a and adf656b, both approved by the owner; both target manifests issued again at adf656b. Regression: `cd v2/verify/soc; python fw2_regress.py` (5 minutes, 49 tests) and `python fw2_shapes.py` (2 minutes, random model shapes).
  No limit of the running time is known. The second change alters no existing firmware image. Do not use the lines in `evidence/runs/fw2_builds_20261222T234808Z_ddccf1/general_fix_trial/`: they overflow for windows of 32,768 samples or more.
- **H2C is final** (ADR-0039): tag `h2c-so3-ws3-20261223` (local), archive `E:/Codex/Fault_V2_Diamond/release/h2c-so3-ws3/`, rules for later changes in the ADR. Never change so3, ws3 or the archive.
- **Acceptance:** E 53 PASS, 3 waived by the owner; R 4 PASS, 4 NOT_SUPPORTED. rc4 receipt: EV-G12-RC4.
- **OEB check and electrical rule check: done** (`p5_h2c_precheck_cvc_20261223T001512Z_99eea7`), both clean, five controls found. cvc_rv 1.1.7 is built without sudo by `asic/h2c/wrapper/precheck/build_cvc.sh`.
- **Magic rule check of ws3: done** (`p5_h2c_magic_drc_20261223T003305Z_aeb65d`). ChipFoundry's optional check says FAIL, 2 markers of met4.5b in the whole wrapper. Both come from the PDK's abstract of the SRAM and are gone with the SRAM as drawn, so ws3 was not changed.
  Latch-up tap distances: 0 markers. Scripts: `precheck.sh ... magic` (16 minutes, one thread), `precheck/magic_controls.sh`.
- **Open at that time:** LAB04, the pin of the new firmware commit in the ecosystem, a board run of the fixed firmware. What became of them is in the section above.

## Update 2026-12-23 closing
- **Core so3 PASS** (`p5_h2c_signoff_so3_20261222T142706Z_782b713`) and **Caravel wrapper ws3 PASS** (66 checks, `p5_h2c_signoff_ws3_20261222T222343Z_3082211`), 25 MHz TT. Nine corners also with a 5 % derate.
- **Precheck:** only `openram_sram_check` and `klayout_beol` fail, both inside the OpenRAM macros. `oeb` ran later the same day and passes. This layout cannot be submitted.
- **Simulation with delays** (SDF, xsim): TT, FF, SS pass on so3; controls at SS fail as they must: 30 ns gives 6 violations (first hop wrong or missing), 20 ns gives no output. xsim 2022.2 drops INTERCONNECT entries without a message:
  `asic/h2/signoff/sdf/wire_delays.py` folds the wire delays into the receiving cells and a probe checks the delays in every run. H2's runs of 2026-12-17 lacked them and were repeated.
- **Original 1.0 CNN on 2.0:** 852 instead of 11,304 cycles (`benchmarks/cnn10/`). Spec section 11 asked for it and it was missing.
- **Documents:** datasheet, LIMITS, claim map, changelog, STATUS, ACCEPTANCE, `FINAL_REPORT.md` (four statuses as in spec Phase 12). rc2 receipt: EV-G12-RC2.
- The spec file is in the owner's Codex attachments (sha256 8ddd45f4); do not add it to the repo without asking.
- **Open at that time** (all answered later the same day, see above): (1) firmware counter fix (ADR-0038, verified, not applied; E54 waits for it); (2) OpenRAM: keep as a study or rebuild with an accepted SRAM;
  (3) LAB04 registration draft of the ecosystem; (4) cvc v1.1.7 plus apt packages for the OEB check; (5) pin map and pad modes.
- Not done: timing and simulation with the real Caravel harness, fill-aware extraction. (Magic rule check: done later the same day, see above.)

## Update 2026-12-23 01:55
- **H2C core so3 PASS** (r106, 59 checks). **Wrapper ws2 FAILED and is kept:** the supply rings of the frame never touched the core straps (a regex in
  `wrapper/assemble.py` did not match). Repaired by `wrapper/straps.tcl` (w16 to w17, `build.sh -s`), `assemble.py` fixed, every build now runs `check_power_grid`.
  The verdict of `signoff_verdict.py` also requires netgen's own final sentence. so3 and H2's so2 still pass the stricter verdict.
- **ws3** (w17) is running: chain log `h2c_wrap/signoff/logs/ws3_chain.log`; then `after3.sh` (corners, 5 % derate, EM) and `pc4.sh` (precheck lvs, feol, beol).
  Its netlist is already proved equal to the RTL (`wrap/eqv/ws3/equiv.json`). Light precheck groups done: only `openram_sram_check` fails, as expected.
- **Firmware counter: verified here, High, open** (ADR-0038, evidence `fw2_wrap32_20261222T173754Z_a7ebe2`). Only `-DFAST_GAP` builds. The one-line fix is
  verified and NOT applied: `v2/runtime/fw2` is pinned by the ecosystem and by both target manifests. The owner decides. E54 becomes BLOCKED because of it.
- **Next, in this order** (scripts in `E:/Codex/Fault_V2_Diamond/h2c_helpers_20261222/close/`): (1) ws3 verdict PASS, `after3.txt` and `pc4.txt` clean; else find the
  cause, never relax a check. (2) `IMPL=h2c_wrap col.sh ws3 w17` and verify the receipt. (3) `idx.py` rows EV-P5-WRAP-WS3 (verdict, meta, equiv, precheck). (4) `p8.py <so3>
  <ws3>`, then `docs/datasheet/fill_impl.py`, reread. (5) `docs2.py <so3> <ws3> <ws2>`. (6) `close.py <so3> <ws3>` (ACCEPTANCE E54 BLOCKED, E56 PASS, STATUS.md). (7) `fin.py`
  fills `v2/FINAL_REPORT.md` (uncommitted draft). (8) audit, `test_release_check`, commit. (9) `rc.py 2.0.0-rc2` on the clean commit, then commit its receipt with an INDEX row.
- Optional, prepared: SDF gate-level run of H2C (`h2/signoff/sdf/run_sdf_h2.sh h2c_c4j so3`, then `h2c/signoff/power/run_gls.py sdf`). About 45 min per corner.
- Keep at least 4 GB of Windows commit free; the interlayer DRC needs 17 GB in WSL. The WSL crash of 2026-12-22 22:02 came from Windows running out of commit.
- **Questions for the owner (ask once at the end):** the firmware counter; OpenRAM ban (keep as a study, or rebuild with CF_SRAM_1024x32 / SRAM22); LAB04 (a) to (c);
  optional cvc_rv download for the OEB check; wording of E56's "four status classes"; approval of the pin map and pad modes.

## Update 2026-12-22 evening (H2C physical sign-off)
Owner's order: finish the whole Fault-V list (P5-3, P5-4, P3, P6, P4-ATPG, P8, E54/E56), collect the decisions that need the owner, ask once.
Implementation dir in WSL Ubuntu-D: `~/fv2_asic/ppa/h2c/h2c_c4j`. Helper scripts: `E:/Codex/Fault_V2_Diamond/h2c_helpers_20261222/` (they use the old
scratch path for logs; adjust `S=`). Export `FV2_PPA=h2c FV2_TOP=fault_v_h2c_top`. WSL needs a keepalive (`wsl -d Ubuntu-D -- sleep infinity`).

**Done today**
- so2 (run r97) FAILED and is kept: 65 slew violations at TT/RC max, and the fill check stopped on an empty 104 x 7 um corner tile.
  DRC, antenna, STA setup/hold, IR, LVS and the LVS control were clean.
- Cause of the slews: the early extraction used nominal wire/via resistance in all RC corners. `signoff/early/rcx.tcl` now loads the corner's
  tech LEF values; its SPEFs equal the sign-off SPEFs net by net. Every early RC-max/min number before 18:20 today is optimistic.
- r98 to r106 repaired it (repeaters, stronger cells, hold cells, diodes). **r106**: nine corners met, also with 5 % OCV derate (worst setup
  SS/max +0.48, worst hold FF +0.016); slews 0 except 324 SRAM address/mask pins (0.04 ns limit of the TT-only macro model); antenna 0;
  no new DRC marker against r97; connectivity audit 99,190 nets, 0 split. Early checks, not the formal sign-off.
- `check_full_fom_h2.py`: a last strip under 100 um joins its neighbour; every tile must still hold fill. Passes on so2's fill (25 tiles).

**so3 (r106) so far, 19:52**: KLayout DRC 0, antenna 0, STA at the three TT corners 0 setup, hold, slew, cap and fanout violations (worst setup
+10.66, hold +0.196), IR worst drop 0.457 mV, LVS 0 errors, LVS control 71 mismatches (detected). Fill generation was running; no verdict yet.

**New open item**: the BEOL interaction DRC on so2's UNREPAIRED fill finished with 72 markers, all `li.1` (LI width). The first ones sit at
(2502, 1960), inside an SRAM; 55 nm apart. Cause not looked at yet. Probably needs LI fill islands removed there, as `repair_li_fill.py` does for li.8.

**Running when written (19:2x)**
- so3 = full chain on r106 (`h2c_signoff.sh r106 so3`, log `h2c_helpers` name `so3.txt` in the old scratch folder, and `signoff/logs/`). so2 took 53 min.
  It WILL fail on fill density: so2's fill has 57 LI windows above 0.60 (max 0.634) and 15 MET2 windows below 0.35 (min 0.346).
- `rd.sh`: first trial of the new `v2/asic/h2/signoff/fill/repair_density.py` on so2's fill, output `~/fv2_asic/tmp_rd/` (`density_repair.json`,
  `sliding2.json`). Finished: **all density limits pass on so2's repaired fill** (LI max 0.596, MET2 min 0.353). The grid check and the BEOL
  interaction DRC have NOT been run on the repaired fill. `fill2.sh`: BEOL interaction DRC on so2's unrepaired fill.

**Next, in order**
1. Call repair_density.py in `fill/run_fill.sh` after a failed density check, re-check density, and let the later screens (grid, FOM, BEOL)
   use the new fill. Do not edit run_fill.sh while it runs. Then rerun
   `run_fill.sh h2c_c4j so3` (it reuses the generated fill; FILL_TECH=sky130A-GDS-dense-FOM-c.tech BEOL_MEM=12000m) and the verdict step of
   `run_signoff.sh`.
2. Equivalence of r106 (the P1-eqy2 route proof is for r97): copy `runs/h2c_r106/edit.nl.v` to a new folder with `renamed.json` (old entries from
   `eqy/renamed.json`; `_168793_` was replaced in r98 under its own name) and run `eqy/run.py` cases route and route_bad.
3. Gate-level activity again on r106's netlist (`signoff/power/run_gls.py gate ...`), because the cells changed. Then P6: `run_power_h2.sh`,
   `run_power_saif_h2.sh`, `run_em_h2.sh`; P3: `pvt/run_pvt_h2.sh h2c_c4j so3`.
4. P5-4 wrapper: rebuild from r106 (`bw.sh r106 <w>`, `bd.sh`, then `wr.sh`; delete the old `wrap/w5..w9`, built from r97 with the wrong RC). w9 met
   nine corners without derate, but only with the old resistances. Still to do: audit, KLayout DRC, LVS, fill, CEC, cf-precheck.
5. P4-ATPG (`v2/asic/h2d/run_quaigh_h2d.sh`, `--memory` about 16000m, alone), P8 datasheet and LIMITS from so3, E54/E56 last.
6. HOTSPOT_R4.md needs a round-5 entry for r70 to r106. Run the engine regression (`reg.sh`, 50 of 51 expected): it has NOT been rerun since the
   trunk/join/branch/strip changes.

**Questions for the owner (ask once, at the end)**
- cf-precheck has `openram_sram_check`: OpenRAM SRAM macros are no longer accepted for tapeout. Our 18 macros are OpenRAM. Needs a decision.
- Download of the golden `user_project_wrapper_empty.gds` for the precheck XOR (state file, source, size first).
- LAB04 registration (ecosystem `docs/coordination/LAB04_REGISTRATION_INPUT.md`): who runs and audits, how B0/B1/B2 are explained, simulation only.
- The ecosystem session waits for the H2C freeze data (commit, folder, tag, archive path, hashes, per-corner numbers); show the owner the draft first.

## Standing rules (read first)
- Repo: `E:\Codex\Fault_V2_Diamond\fault-v`, branch `research/fault-v2-diamond`. Published on 2026-12-23 (`main` and release `v2.0.0` on GitHub, `Ian684/fault-v`; the owner wants only `main` there: push with `git push origin HEAD:main`, never the research branch; the local branch named `main` is unrelated). **Never push on your own:** each further push or release needs the owner's word in chat.
- Read `v2/CLAUDE.md` (session protocol), `v2/STATUS.md`, `v2/docs/acceptance/ACCEPTANCE.csv`, `v2/asic/h2/G9_ROUTING_HANDOVER.md`.
- Never edit the pinned paths listed in `v2/CLAUDE.md` (rtl, runtime/fw2, fpga/fw_v1, verify/fw_v1, tools/fv2c.py, spec/{abi_v1,
  numeric_contract,theorem_R,cert_theorem}.md, contracts, scripts/make_target_manifest.py, fpga/g8_board, verify/board, models,
  reference/oracle.py; evidence/{g1,g3,g8} append-only). Never edit the ecosystem repo.
- Never lower a threshold, margin or check to make something pass; never reword a pass condition. Keep failed runs.
- Evidence classes stay separate: SIM, THEORETICAL, SYNTH, ROUTED, BOARD_MEASURED, ASIC_ESTIMATED.
- Ask the owner before: sudo, board work, downloads, anything paid, eligibility questions, irreversible actions, exceptions/waivers.
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` (owner's rule for this repo).
- `v2/verify/b4_picorv32/pico_args.txt` is never staged.
- EDA tools run in WSL (`wsl -d Ubuntu-D -- bash <script>`), workspace `~/fv2_asic` (= `/work` in the LibreLane container,
  image `ghcr.io/librelane/librelane@sha256:02d50f25...`). WSL has ~15 GB RAM: run one 8 GB container at a time.
- Owner replies in Traditional Chinese. After any commit touching `v2/asic` signoff results or pinned paths, the ecosystem
  session wants an impact block (commit, paths, pinned yes/no, software effect).

## Where things stand (2026-12-14)
- G0-G8 PASS, G10 board PASS (SIM + BOARD_MEASURED), E50 PASS (owner decision). Acceptance: E 44 PASS / 1 PARTIAL / 1 WAIVED / 10 NOT_RUN;
  R 2 PASS / 3 NOT_SUPPORTED / 3 NOT_RUN.
- **G9 (H2 ASIC, impl `p860x590k5r`)**: routing DRC 0, antenna 0 (eco round 8, odb sha d0c29632). Signoff attempt so1 = FAIL:
  KLayout DRC 0, LVS clean (+ negative control fails as required), setup clean (+8.09 ns), IR reported, fill BEOL DRC 0;
  failing: hold 57 (WS -0.361 ns max corner), max slew 3,040 pins / 288 nets, max cap 278, sliding density FOM 185 windows /
  LI 1 window (MET5 fixed by fill tech variant c). Details and history: `v2/asic/h2/G9_ROUTING_HANDOVER.md`.

## Open tasks, in order

### T1 (running when written) RC ECO round rc1
- Started: `wsl -d Ubuntu-D -- bash /mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/rc/run_rc_h2.sh rc1`.
  Plan: 284 resizes (263 buf_1->buf_2, 4 clock roots clkbuf_8->clkbuf_16), 4 rebuffers, 19 hold endpoints, 14 skipped.
- Result: stage E route DRC 0 but antenna 74, so it stopped at route_check (exit 1; expected). Continued with
  `bash v2/asic/h2/flow/rc/rc_antenna_tail_h2.sh rc1 4` (diode-only rounds rc1a1.., then post/sdc/STA; last line
  `RC_TAIL_END ...`). If it was interrupted: check `eco/rrc1a*.log` and rerun the remaining steps by hand.
- **rc1 result (2026-12-14):** antenna 74 -> rc1a1 5 -> rc1a2 0, DRC 0, KLayout DRC 0; 3-RC STA: hold clean (WS +0.137 ns),
  setup +8.14 ns, max slew 85 (max corner; 13 nom), max cap 8 (max corner), fanout 0. So rc1 is not yet clean.
- **Next: rc2** = `wsl -d Ubuntu-D -- bash /mnt/e/.../v2/asic/h2/flow/rc/g9_rc2.sh` (inputs from rc1a2 via RC_IN_*). If it stops
  at route_check with antenna > 0: `bash rc_antenna_tail_h2.sh rc2 4`. Do not run it together with run_fill.sh (RAM).
- Output: last line `RC_CHAIN_END ...` with per-step codes; files in `~/fv2_asic/ppa/h2/p860x590k5r/rc/rc1/`,
  route `runs/h2_eco_rrc1/`, post+STA `signoff/rc1/`. Read `v2/asic/h2/flow/rc/README.md`.
- Done when: route DRC 0 and antenna 0; 3-RC STA has setup/hold WS >= 0 and 0 setup/hold/slew/cap/fanout violations on
  nom/min/max. If not: next round `rc2` from rc1's result (the script currently hard-codes so1 inputs: parameterise input
  odb/STA dirs first). If antenna > 0 after the reroute: diode rounds like `v2/asic/h2/flow/eco/eco_k5r_ant4.sh`.

### T2 Fill density on the rc1 result
- `prepare_post.py` now inserts decap cells before plain fill cells (c833b09), to raise FOM in standard-cell rows.
- Run: `FILL_TECH=sky130A-GDS-dense-FOM-c.tech bash v2/asic/h2/signoff/fill/run_fill.sh p860x590k5r rc1` (after rc1's post).
- Check `signoff/rc1/fill/reports/sliding_density.json`: every layer 0 failed windows (limits unchanged: FOM 0.33-0.57,
  LI/MET1-4 0.35-0.60, MET5 0.45-0.76). There is **no FOM exception** (an earlier one was withdrawn; see handover).
- If LI still fails 1 window (x 210, y 560 um, 0.347): try a denser LI fill variant the same way as `fill/mk_tech_c.sh`.

- **rc1 fill (2026-12-14, tech c + decap cells):** sliding density 0 failed windows on every layer (FOM 185->0, LI 1->0), FOM
  geometry 24/24 tiles. BEOL fill DRC was OOM-killed at 7 GB (rc 137); rerun with `BEOL_MEM=12000m` (pattern reused): FILL_END rc=0, BEOL 0 items / 155 categories.
  rc2 (+rc2a1): DRC/antenna 0, hold +0.137, setup +8.15, max cap 0, max slew 24 (max corner; 13 nom), all on clock net
  clknet_1_1_0_clk (clkbuf_16 already; 3.84 mm, 1.02 mm on met1/met2). rc3 (`g9_rc3.sh`, 832eb36) reroutes that net on
  met3-met5 with no cell change (new plan class 'reroute'). **rc3 was worse** (router kept met1/met2, wire 4.26 mm; slew 24,
  nom 18, min 3, cap 1, hold 3 on max): discarded, rc2 stays the base. Cause of the slow convergence: the signal nets'
  sinks are within ~300 um of the driver but the wires detour to 2.2-2.4 mm (congestion near x 1800-2000, y 2400-2750),
  and rc1-rc3 kept stacking buf_4 at the driver. **rc4** (5c31282, `g9_rc4.sh` from rc2, tail chained): buf_4 drivers ->
  buf_6, clock net split (plan class 'split': one clkbuf_16 per side of the driver, halfway to the load group). The split
  adds one clock stage on branch clkbuf_1_1_0: hold must be rechecked; if hold fails, rc5 from rc4 adds dlygates.
  **rc4 result:** antenna 9 -> rc4a1 0, DRC 0; hold clean (+0.137), setup +8.40, nom/min clean; max corner only: slew 12
  (-0.028 ns) + cap 1, all on the net driven by `_119604_`. **rc5** = `bash g9_rc_next.sh rc4 rc4a1 rc5` (generic
  launcher, 463e215; chains the antenna tail). Then: `bash g9_rc_next.sh rc5 rc5aN rc6` if still not clean.
  **rc5 result: CLEAN** (1 resize; route DRC 0 / antenna 0 without diode rounds; post + 3-RC STA metric checks all pass:
  hold +0.137, setup +8.40, slew/cap/fanout 0). **T1 done.**
- **so2 started** (`wsl -d Ubuntu-D -- bash /mnt/e/.../v2/asic/h2/signoff/g9_k5r_so2.sh`, db99bac): fresh post + full
  run_signoff on rc5 (fill tech c, BEOL_MEM 12 GB). Result: `signoff/so2/verdict.json` and the last line SIGNOFF_VERDICT.
  If it was interrupted, rerun it (inputs are frozen copies; delete nothing, failed runs stay).
  After a clean round: fill on it with `FILL_TECH=sky130A-GDS-dense-FOM-c.tech BEOL_MEM=12000m`.

**2026-12-14: T1-T3 DONE. so2 SIGNOFF_VERDICT PASS** (evidence/g9/so2, ADR-0031, G09_REPORT; E42 PASS, E43 PARTIAL).
Remaining G9 work = T3 bullets below from "Then:" (E41 identity record, E43 average EM, E44 trials, E45 power/sweep).

### T3 Final G9 signoff so2
- On the clean ECO result: `prepare_post.py` (not --dry) -> `run_flow.sh` post -> `run_signoff.sh` (see
  `v2/asic/h2/signoff/g9_k5r_so1.sh` for the exact sequence). Verdict must be `SIGNOFF_VERDICT PASS` (`signoff/<tag>/verdict.json`).
- Then: >= 3 trials / power / 40 and 50 MHz (E41-E45), ADR for flow deviations (keep-outs, ECO rounds, SDC walker changes,
  decap fill, fill tech c), `v2/G09_REPORT.md`, ACCEPTANCE rows E41-E45, STATUS tallies, evidence INDEX entries.
- Send the ecosystem session the G9 signoff impact block (commit, GDS/netlist sha256, report path).

### T4 Pre-silicon plan (`v2/docs/presilicon/PRESILICON_PLAN.md`)
- P2 SRAM: full-macro ngspice is not feasible on this machine (recorded). Optional: a column/bitcell slice testbench, reported
  as a different netlist. March C- is ecosystem-owned.
- P3 multi-corner STA (ss/tt/ff x RC), P4 DFT variant H2D, P4b/P5 H2T (after G9 signoff; spec `v2/spec/h2t_arch.md`),
  P6-P9 as listed in the plan. H2T must include the RTL fixes for Codex review r1 t4 #4-#8, #10
  (`v2/docs/reviews/CODEX_R1_TRIAGE.md`) with directed tests.

### T5 Remaining acceptance rows
- E49 PARTIAL (needs ASIC area: becomes possible after G9 signoff), R06/R07/R08 NOT_RUN.
- Competition tasks (E52/E53, forms, deadlines) are out of scope for this handoff (owner, 2026-12-17).

## Update 2026-12-17 (latest; read this before T1-T5 above)
- Commits: e2849a9 E43 PASS (EM screen, `asic/h2/signoff/em/`), 2f1e000 E45 PARTIAL (`signoff/power/`), 2ecbf9b + 8d69d6c
  E44 PARTIAL (four H2 floorplan trials in `evidence/g9/floorplan_trials/`), 5bafc07 P3 analysis PARTIAL (`signoff/pvt/`).
  Acceptance now: E 46 PASS / 3 PARTIAL (E44, E45, E49) / 1 WAIVED / 6 NOT_RUN.
- E45: 40.6 mW at default activity (SRAM 62%), 40 MHz met (+0.90 ns worst RC), 50 MHz not (-2.11 ns). Missing for PASS:
  workload activity (gate-level sim of a real program -> SAIF/VCD on the final netlist -> `read_saif`/`read_vcd` in
  `power_sweep_h2.tcl`).
- E44: missing for PASS = the same trials on H1 (same flow as `flow/sweep_fp.sh`).
- P3: SS 25 MHz setup -2.00 ns with ~10k slew violations; FF hold +0.0018 ns; SRAM TT only. Repair belongs to H2T (P4b/P5).
- Codex worktrees (sparse checkouts, base 5bafc07; create new ones the same way, a full checkout takes > 20 min):
  `wt-r07` (codex/r07, R07 audit), `wt-e41s` (codex/e41s, E41 identity record), `wt-e55` (codex/e55, release tooling).
  Task briefs were in the scratchpad (task_*.txt). Verify each branch before merging; fill ACCEPTANCE yourself.
  A stale full worktree `wt-e41` (codex/e41) may exist: remove it with `git worktree remove --force`.
- Next after those: H2T (P4b) with the six RTL fixes (pinned `v2/rtl/`: ecosystem impact report required), P4 DFT H2D.
- Later the same day: R07 NOT_SUPPORTED (91f94b3, Codex audit `docs/reviews/R07_AUDIT.md`), E41 PARTIAL (4b1d499: all identities
  equal incl. PDK Ciel 8afc8346; open only the owner's reading of "same capacity", memory equal vs. H2's extra 2.0 engine),
  E55 PARTIAL (c8d0309 checker `scripts/release_check.py`, 90b4300 audit on main: 15 issues, listed in the E55 row).
  Acceptance: E 46 PASS / 5 PARTIAL (E41, E44, E45, E49, E55) / 1 WAIVED / 4 NOT_RUN; R 2 PASS / 4 NOT_SUPPORTED / 2 NOT_RUN.
- Running when written: Codex H2T-0 in worktree `wt-h2t0` (branch codex/h2t0, base ee7217f): the six t4 RTL fixes in a new tree
  `v2/rtl/h2t/` with directed tests in `v2/verify/h2t/` (each must fail on H2 and pass on H2T) and an H2 regression on the H2T
  file list. Brief: scratchpad task_h2t0.txt (summary in this paragraph). Verify: rerun the tests yourself, confirm no existing
  `v2/rtl/` file changed, then merge and send the ecosystem impact block (new pinned path `v2/rtl/h2t/`; H2 unchanged).
- **H2T-0 merged** (1011c59, a675d55, e0fa72c by Codex; reruns by Claude): `v2/rtl/h2t/{fv2_seq,fv2_mmio,fv2_soc}.sv` with t4
  #4-8, #10 fixed plus the h2t_arch §6.2 IRQ flags (0x8C0 read, 0x410 W1C); `v2/verify/h2t/run.py directed|soc|cert`.
  Directed: H2 0/6, H2T 6/6. C08 and B9 regressions cycle-identical. Open for the H2T-1 ADR (`v2/rtl/h2t/README.md`):
  #5 busy config store now returns an error; the fixes are unconditional, which conflicts with "halt mode bit-identical to
  H2" (h2t_arch §2) for busy-config and non-CERT 0x408/0x40C stores: gate them on HALT_ON_TRAP = 0 or change §2 (report to
  the ecosystem either way). Next: H2T-1 (M-mode, exceptions, CLINT, mfvhalt, retirement trace) per h2t_arch §9.
- Ecosystem reply on H2T-0 (2026-12-17, a recommendation, not an owner decision): impact check agrees (new files only, nothing
  bound changed, ecosystem stays on fv2-pynq-k4_75 @ f7272017). It recommends **amending h2t_arch §2** instead of gating:
  "halt mode is bit-identical to H2 on every program that never issues a config store while busy and never touches 0x408/0x40C
  on a non-CERT build", with fixes unconditional and one directed test per excluded access showing H2/H2T differ only there.
  The H2T target manifest must later carry +0x8C0 / +0x410 and bus-error codes ENGINE 4 / RANGE 2. Waiting for the owner.
- **Owner decisions 2026-12-17:** (1) h2t_arch v0.3.3 §2: halt mode identical to H2 except seven listed sequencer cases, the
  t4 fixes stay active in both modes (193bdbb; reported to the ecosystem with the full list). (2) E41 PASS: "same capacity" =
  memory capacity. Acceptance now E 47 PASS / 4 PARTIAL (E44, E45, E49, E55) / 1 WAIVED / 4 NOT_RUN.
  Next for H2T: H2T-1 (M-mode, exceptions, CLINT, mfvhalt, retirement trace, §6.2 flag tests incl. §2 case 7).
- **Partial rows, 2026-12-17 afternoon:** E44 PASS (cd082ff, H1 W24 trials same method/image), E49 PASS (889572b, equal-area
  sky130 synthesis layer, `asic/e49/`), E55 audit clean except LICENSE/CHANGELOG.md/RUNBOOK.md (aba4461; checker now supports
  `path@commit`, `data/...`, `[historic: unverifiable]`). STATUS G10 board text corrected (08c635b).
  Waiting: owner's LICENSE choice (the earlier "CC BY-NC OK" was about using Paderborn data, not the project license; the
  repo root LICENSE is MIT from 1.0). E45: Codex hit its usage limit; `codex_queue3.ps1` retries at 12:45 in worktree
  `wt-e45` (branch codex/e45, brief task_e45.txt: GLS of C08 on the so2 netlist -> SAIF; inputs in
  E:\Codex\Fault_V2_Diamond\gls_inputs_so2). Then: read_saif into power_sweep_h2.tcl, E45 row.
- **E55 PASS** (d8d8211 docs, 2e76b0b record): LICENSE MIT (owner delegated: same as repo root) + NOTICE (Paderborn-derived
  weights non-commercial, Speech CC BY, CWRU no license); local release candidate 2.0.0-rc1 in
  E:\Codex\Fault_V2_Diamond\release\2.0.0-rc1 (not published). Use `git -c core.autocrlf=false archive` (RUNBOOK step 3).
  Acceptance now E 50 PASS / 1 PARTIAL (E45) / 1 WAIVED / 4 NOT_RUN (E52, E53 competition; E54, E56 final).
- **Session switch 2026-12-17 ~11:10.** In flight: only E45. The Codex retry queue was started from the old session and may
  have stopped with it. To run E45 by hand (after Codex's usage limit resets, 12:41):
  `powershell -NoProfile -ExecutionPolicy Bypass -File C:\Users\anton\AppData\Local\Temp\claude\s\654528758631\scratchpad\codex_queue3.ps1`
  (brief: same folder, task_e45.txt; worktree E:\Codex\Fault_V2_Diamond\wt-e45, branch codex/e45). If the scratchpad is
  gone: the brief is summarised in the "Partial rows" paragraph above. After it: check the gate-level output words equal the
  RTL C08 run, then `read_saif` into `asic/h2/signoff/power/power_sweep_h2.tcl` (scope tb_gls/dut) and fill E45.
- **E45 PASS (2026-12-17 afternoon).** Codex GLS (codex/e45, cherry-picked) on the so2 netlist: C08 24/24 words equal the RTL
  soc.log (checked by Claude). SAIF power at 25 MHz TT: 42.2 mW per active hop (SRAM 25.2, clock 8.2, seq 7.3, comb 1.5),
  40.6 mW waiting, 35.3 uJ/hop; IR/EM rerun with the active SAIF still PASS (0.612 mV, 20.2%). SRAM liberty power is per
  clock (same energy for all csb/web states), so SRAM power is activity-independent: noted as a limitation.
  Scripts: `asic/h2/signoff/power/{power_saif_h2.tcl,run_power_saif_h2.sh}`, `em/run_em_h2.sh <impl> <tag> [saif]`.
  Acceptance now E 51 PASS / 0 PARTIAL / 1 WAIVED / 4 NOT_RUN. Triage t2 #7 closed.
- **G9 closed 2026-12-17: PASS WITH DOCUMENTED SHORTFALLS (ADR-0033).** ADR-0032 is reserved for the H2T-1 core ADR (Codex
  task `docs/handoff/codex_task_h2t1.txt`, worktree E:\Codex\Fault_V2_Diamond\wt-h2t1, branch codex/h2t1, runner
  `docs/handoff/codex_run.ps1`, output E:\Codex\Fault_V2_Diamond\codex_runs\h2t1_out.md). Review t6 #5/#7/#8 closed (4e3dfd5, 34976c5).
  E51 clean-checkout rerun after the l4 extract fix started 2026-12-17 (result in evidence/runs/e51_clean_*).
- **2026-12-17 evening, Codex queue** (usage limit until 17:45; runner `docs/handoff/codex_run.ps1`, outputs in
  E:\Codex\Fault_V2_Diamond\codex_runs\<name>_out.md): 17:50 `h2t1c` (continue H2T-1 in wt-h2t1; 82f3afc + uncommitted
  tests there), then `p1eqy` (wt-p1eqy), `p1sdf` (wt-p1sdf), then `p4dft` (wt-p4dft). Briefs: docs/handoff/codex_task_*.txt.
  Verify each (rerun its tests, check no pinned path except v2/rtl/h2t for H2T) before cherry-picking; H2T-1 merge needs an
  ecosystem impact block (v2/rtl/h2t, ADR-0032, trace format).
- Done today besides: P1 split arch tests 147/147 PASS (9900036), CDC/RDC and SRAM port-conflict arguments, R06 PARTIAL
  (ASIC same-capacity layer), R08 PASS (tracking), G9 closed (ADR-0033), E51 run 5 PASS, review t6 #5/#7/#8 closed.
- **18:55 Codex quota hit again (resets 22:47).** Queue stopped by me. State: `h2t1c` FINISHED (wt-h2t1, commits 82f3afc..6710a9c,
  report codex_runs\h2t1c_out.md; Claude re-verifying before merge). `p1eqy` stopped part-way: wt-p1eqy has 5c2725d plus 6
  uncommitted files; resume with a continuation brief after 22:47. `p1sdf` and `p4dft` not started.
- **H2T-1 merged (38faa34..90032da, cherry-picked from codex/h2t1).** Claude rerun before merge: core.py OK; directed h2t 6/6
  PASS (h2 fails them as expected, no traps); soc C08 h2 = h2t 258,532 cycles, 12/12 hops; cert B9 h2 = h2t 668,298 cycles;
  legacy 5/5 PASS. Not rerun by Claude: formal (73 checks), arch suites, fw suites (Codex receipts in evidence/runs/h2t1_*).
  Open per ADR-0032 draft: 4 multiply proofs timed out, privileged signatures unavailable, legacy ISA test 8/9 (expects CSRRW mstatus illegal).
- **Owner, evening: "codex的部分你先做吧" — Claude does the Codex tasks itself; Codex queues stopped, nothing delegated.**
  State at 20:00:
  - **H2T-2 (divide, U-mode, PMP) done by Claude in main** (c4f6f1a, bd0d7f6, 5722224): rtl/h2t/h2t_div.sv,
    h2t_pmp.sv, CSR/priv/FSM changes; tests verify/h2t/core2.py (15/15), div.py (200,576 vectors), pmp.py
    (50,000 vectors), arch M/div,divu,rem,remu PASS; C08 258,532 / B9 668,298 unchanged; CPU area 252,719 um^2
    (H2T-1 202,870). ADR-0032 has an H2T-2 section. Running: full regression `verify/h2t/regress_h2t2.ps1`
    and formal/csr/DIV-mutant (`run.py formal|csr`, FV_MUTANT=div). Then: RESULTS_H2T2.md, ecosystem impact block.
    wt-h2t2 (codex/h2t2) is unused: remove it.
  - **P1 SDF GLS**: asic/h2/signoff/sdf/ (SDF per corner from so2, xsim with SDF). SRAM CELL blocks are dropped from the
    SDF (no specify block in the SRAM model). TT 40 ns PASS (24/24 words, 0 timing violations); FF 40, SS 40, SS 45 running.
  - **P6 fill margin committed** (20a368d): SS/45 tolerates about +6.5 % capacitance, FF hold about +9.4 %. Owner items listed
    in asic/h2/signoff/fillmargin/RESULTS.md.
  - **P4 DFT (H2D)**: scan chains inserted (asic/h2d/, 8 chains, 7,292 flops); Fault ATPG OOM; Quaigh ATPG OOM at 12 GB
    after 87 % of faults (random phase 62.93 %): rerun with more memory when the machine is idle. Scan-shift power
    estimate from E45 activity 0.5: about 101 mW at 25 MHz (functional about 41 mW).
  - **P1 eqy** (wt-p1eqy): equiv_h2d rerun still running; then equiv_rtl(_bad), equiv_h2d_bad; commit and cherry-pick.
- **20:05 update (Claude stopped at usage limit).** Results since 20:00:
  - SDF GLS: TT 40 PASS, **FF 40 PASS** (24/24, 0 violations). **SS 40 and SS 45 FAIL at cycle 25 with X on debug_status**
    (`Fatal: Boot/halt 25 1 0000XX0X`, no timing-violation messages) -> testbench/boot issue at SS delays, not yet diagnosed.
    Suspect: tb_sdf.sv forces `dut.net81` (loader running flop) for one negedge-to-negedge window; with SS clock-tree delay
    that window may not cover the capturing edge. Next: dump waves around cycles 10-25 at SS, fix the tb, rerun SS 45 (STA
    positive) and SS 40 (STA -2.0 ns, expected to show violations). Then write asic/h2/signoff/sdf/RESULTS.md and commit
    the sdf/ scripts (not committed yet).
  - eqy: **equiv_h2d PASS** (s1 vs H2D scan netlist with scan off: 60,181/60,181 proven, wt-p1eqy receipt
    p1_eqy_equiv_h2d_20261217T112517Z_d188d5e). Running (br9zl4w11): equiv_h2d_bad (must fail), equiv_rtl, equiv_rtl_bad.
  - Formal DIV mutant: engine FAIL on all 4 checks (non-vacuity shown; replay ERROR rc=16 = missing yices, as H2T-1),
    receipt h2t2mutdiv_formal_20261217T115620Z_4efe39. Formal/csr rerun on the fixed flow running (b3lj1a8h5).
  - H2T-2 regression (`regress_h2t2.ps1`): core2, core, div, pmp, directed, soc PASS; legacy PASS; cert/jobs/isa/fw/arch
    still running. Fill the results into verify/h2t/RESULTS_H2T2.md (draft, uncommitted; placeholder RESULTS-PENDING)
    and commit it with ADR-0032 H2T-2 section, rtl/h2t/README.md, PRESILICON_PLAN rows (all uncommitted).
  - Scan flush (asic/h2d/flush_h2d.py, tb_flush.sv, uncommitted): chains 7x912 + 908 = 7,292, all bits match; rerun with
    better random inputs running (bq3hh4eak) for the uniqueness check. Then asic/h2d/RESULTS.md (scan, flush, equiv,
    Quaigh OOM -> rerun with ~14 GB when idle, scan-shift power ~101 mW) and commit asic/h2d/.
  - Remove unused worktrees wt-h2t2, wt-p1sdf, wt-p4dft, wt-h2t1 when done.
  - isa (h2t2_isa_20261217T120432Z_f291e3) rc=1 is expected, not a bug: the random ISA differential PASSES (30 programs,
    10,174 retirements, 0 mismatches); only the frozen H2 directed cases div/divu/rem/remu fail because they expect
    Zmmul's illegal halt, while H2T-2 now executes divide. Record as an expected H2T-2 difference in RESULTS_H2T2.md.
  - Scan flush rerun PASS (p4_scan_flush_20261217T120134Z_c053a2); jobs PASS (h2t2_jobs_20261217T120201Z_e51809).
    The 5th failing directed case is csrrw: the same known H2T-1 difference (H2 expects CSRRW mstatus illegal; H2T has CSRs).
- **22:00 update (Claude).** Since 20:05:
  - SDF GLS done, commit 23dc62f (`asic/h2/signoff/sdf/RESULTS.md`): xsim applies SDF values 1000x too small
    (measured), fixed by scaling; TT 40 / FF 40 / SS 45 PASS, SS 40 fails with setuphold violations (positive control).
  - H2T-2 formal done: 48/48 (MUL* now under ALTOPS via an ifdef in rtl/h2t/fault_v_cpu.sv), CSR 33/33 after fixing
    the wrapper's HPM assertion for U-mode, MUL and DIV mutants caught. Regression 13/15 PASS, the two rc=1 are the
    expected H2-vs-H2T differences. All in `verify/h2t/RESULTS_H2T2.md` (committed with this update).
  - formal.sh now wraps its body in { ...; exit; } so editing it during a run cannot break that run.
  - Still open: eqy negative controls + RTL equivalence (wt-p1eqy, running), H2D write-up and commit
    (`asic/h2d/`: scan chains, flush PASS p4_scan_flush_20261217T120134Z_c053a2, Quaigh OOM rerun), P6 peak power,
    worktree cleanup, owner questions (SS period, hold margin at next PnR).
- **2026-12-18 update (Claude).** Since 22:00: SDF GLS (23dc62f), H2T-2 formal and docs (01aa4c4), H2D scan/flush/eqy
  scan-off (1d01a12) and P6 peak power (ec6125e) are all committed; worktrees wt-h2t2, wt-p1sdf, wt-p4dft, wt-h2t1 removed.
  - Owner delegated the two open questions. Measured first (p6_fillmargin_ss47_20261218T025157Z_3d7ca1): SS slack grows
    only 0.5 ns per ns, so 47 ns does NOT cover +20 % C (-0.13 ns); 48 ns does (+0.37 ns). Decided: SS stated at 48 ns
    with fill margin (TT/FF 40 ns); hold margin >= 50 ps at the next H2 PnR, G9 layout not re-signed now.
    Recorded in asic/h2/signoff/fillmargin/RESULTS.md and PRESILICON_PLAN.
  - Still open: eqy negative controls + RTL equivalence (wt-p1eqy, task running), Quaigh ATPG rerun with ~14 GB.
- **2026-12-18 split (owner: "可以把部分丟給codex").** Codex gpt-6.3-astra medium, workspace-write, own worktrees, writes files only
  (Claude runs docker/WSL tools and verifies before merging):
  - P5 H2C Caravel prep: worktree wt-p5caravel, branch p5-caravel-prep, output v2/asic/h2c/ (wrapper, pin map DRAFT, LA map,
    boot path + CDC note, floorplan/config DRAFT, cocotb scaffold). Log codex_runs/p5caravel_20261218.log.
  - P8 datasheet draft: worktree wt-p8ds, branch p8-datasheet, output v2/docs/datasheet/ (H2_DATASHEET.md, LIMITS.md).
    Log codex_runs/p8datasheet_20261218.log.
  - Claude keeps: eqy wrap-up (wt-p1eqy), Quaigh ATPG rerun, H2T-3 (pinned v2/rtl), P5 place-and-route and precheck runs.
- **2026-12-18 afternoon (Claude).** Merged: P5 H2C prep a0eff1f + a3224aa (clock 40 ns), P8 datasheet 7404ef6, H2T-3
  788e25e (PLIC/MEI/nesting/UART RX/GPIO change, spec v0.3.4, regression all expected). Codex hit its usage limit
  (resets 16:27 local) on the P8 bring-up task: worktree wt-p8bringup (branch p8-bringup) is clean; rerun the same brief
  (scratchpad brief_p8b.md, copy in docs/handoff if needed) after the reset. eqy h2d_bad still in equiv_simple.
  Next: H2T contract freeze needs the owner (new target manifest, ecosystem ★); P5 place-and-route on the wrapper.
- **2026-12-18 evening (Claude).** Codex P8 bring-up package merged (cd19d17, v2/bringup/: plan, 6 UART images, host
  tools). Verified by booting every image on the H2C core top in xsim: 10/10 match the plan (p5_h2c_images_*).
  Worktree wt-p8bringup removed. Next: P5 synthesis/PnR of the H2C wrapper (mine, heavy); eqy still running.
- **2026-12-18 night (Claude).** In flight, all in parallel:
  - H2T-4 (Codex 680d2d3 on branch h2t4, worktree wt-h2t4): sequencer context save/restore + EPOCH mask (spec v0.4.0).
    core4 4/4 PASS, mutant caught (h2t4_core4_*); spec wording fixed by Claude (uncommitted in wt-h2t4); full
    regression `regress_h2t4.ps1` running in wt-h2t4. Merge after it passes; report ◎ (spec + v2/rtl/h2t).
  - Codex (one worktree each, launched by scratchpad launch_codex.ps1): wt-h2t3f (H2T-3 PLIC/IO formal,
    brief codex_task_h2t3_formal.txt), wt-p5wb (H2C Wishbone load + stream path, codex_task_p5_wishbone.txt),
    wt-p7board (P7 board, codex_task_p7_board.txt). Codex writes; Claude runs and verifies before merging.
  - H2C core synthesis done (fad1594, SYNTH): 0.828 mm2 std cells (+18.7% vs H2), 8,927 flops, pre-PnR TT +12.90 ns.
  - H2C PnR `h2c_k5` (v2/asic/h2c/flow/run_ko_h2c.sh, H2 k5 keep-outs, H2 die 2644x3607): floorplan + anchor OK,
    placement running, then rules + grt (congestion check only). NOTE: this die is 87 um too tall for the Caravel user
    area (2920x3520); the Caravel version needs a new SRAM arrangement (next floorplan step).
  - eqy h2d_bad still running (wt-p1eqy). Waiting for memory: Quaigh ATPG (~14 GB), H2T PYNQ-Z2 Vivado build.
- **2026-12-18 night, merged (Claude verified each):** H2T-3 formal (4740528: PLIC P1-P5, IO Q1-Q4 proved, 2 mutants
  caught, rerun reproduces); P7 board draft (7f87311: package worksheet with TO VERIFY items, KiCad 8 schematic,
  BOM, check_netlist.py PASS, generate.py reproduces the files; KiCad not installed here, so ERC/DRC not run);
  P5 Wishbone bridge (5cd1803: WB load/start + stream FIFOs; run_wb 10/10, run_echo PASS, run_images 10/10).
  The bridge raises fault_v_h2c_top to 245 port bits: the running PnR (h2c_k5, h2c_c1) uses the pre-bridge
  netlist h2c_s2 (congestion check only); resynthesize as h2c_s3 (run_synth_h2c.sh, H2C_PORTS default 245) for the
  real H2C implementation. Owner question from Codex: boot-mode pin vs UART-default software select.

- **2026-12-18 late (Claude).** Done / in flight:
  - H2T-4: regression found C08/B9 cycle mismatch; cause = `wire fill_word = ... fw < rwords(fr)` (function reading module
    state in a continuous assignment is not re-evaluated in xsim). Fixed in wt-h2t4 6d82475 (index r_words[fr]); C08
    258,532 / B9 668,298 equal to H2 again; g1_flat PASS on rerun. Full `regress_h2t4.ps1` rerun in progress (log
    scratchpad/regress_h2t4b.log). Then: RESULTS_H2T4.md, merge into main, report ◎. H2's own copy of the pattern
    (`w_valid`) was checked: C08 identical with and without it (h2t4_probe_h2_wvalid_*), no H2 change.
  - H2C global route (c7e74dd): H2 floorplan congests (kept), Caravel-fit 2903x3506 routes with 0 overflow.
    Full flow with the bridge netlist h2c_s3 running as `h2c_c3b` (pin_order adds wbs_* on S, 90ba8c3; h2c_c3 failed
    on the missing pins, kept). Next after route: signoff (DRC/LVS/STA corners) as for H2, then Caravel wrapper GDS.
  - P4 on H2C (0b8f931): scan insertion `v2/asic/h2c/dft/run_scan_h2c.sh 8` = 8 chains (7x1412 + 1407 = 11,291 cells,
    all flops), netlist sha 3b4a0ff2...; flush test `flush_h2c.py` running.
  - Codex: wt-p8ds (H2C datasheet, codex_task_p8_datasheet_h2t.txt), wt-p1cov (P1 coverage, codex_task_p1_coverage.txt).
- **2026-12-18, merged (Claude verified):** H2T-4 (8da84c5 Codex + cdee60c fix + 88f65b4 results): full regression PASS,
  C08/B9 cycle-identical to H2, see v2/verify/h2t/RESULTS_H2T4.md. H2C datasheet (a7402d1 + 854ad0f). P1 coverage
  (e5ba75b + 4badc6c: line 73.9 / branch 65.1 / toggle 36.5 %, rerun identical). H2C scan + flush PASS (ddda447).
  In flight: Codex P1 closure tests (wt-p1close, created from 287f605 = before the H2T-4 merge; rebase or note when
  merging), H2C full flow h2c_c3b, eqy (wt-p1eqy). Open: H2T-4 formal for the context registers; H2C scan-off eqy.
- **2026-12-18 evening, merged (Claude verified):** H2T-4 formal (09397ef + b221b8f: S1-S5 PASS, 2 mutants caught; Claude
  reran S1-S3 + mutants; S4/S5 rerun pending memory). P1 closure (f39171f, core5 11 tests) and core4 in coverage
  (2f59bce + 9b365a2): line 79.2 / branch 74.5 / toggle 51.2 %, seq FSM 13/13, reproduced. Bring-up update (7f1c2f8:
  WB boot, mgmt C not compiled, check_wb.py PASS). Spec open item: lifetime of the cancel result 0x11 after EPOCH.
  Still running: H2C h2c_c3b detailed route, eqy (wt-p1eqy). After route frees memory: H2T-4 formal S4/S5 rerun,
  Quaigh ATPG, H2T PYNQ-Z2 Vivado build, H2C signoff.
- **2026-12-19 (Claude):** abi_v1 §3 clarification merged (41cccf0, ADR-0034, owner-approved). H2C gate-level echo +
  Wishbone 9/9 PASS (579c594, 2aa7ff6). H2T PYNQ-Z2 build scripts `v2/fpga/h2t_board/` (7d87ca4). H2T-5 merged
  (c0acddd + 3a8c424 Codex, 754cee8 Claude verification): MEIP registered (+1 cycle irq bound, spec v0.5.0), CSR/PMP
  path cuts; full regression + H2T-3/H2T-4 formal PASS; PYNQ-Z2 passes at 62.5 MHz (WNS +0.182), fails at 66.7/71.4/76.9.
  Bitstream (not in git) v2/fpga/h2t_board/out/H2T5_K4_62/, sha256 0a11ddc0...
  IMPORTANT: H2C netlist h2c_s3 predates H2T-4 and H2T-5; the running route h2c_c3b validates floorplan/routability
  only. Final H2C: resynthesize (run_synth_h2c.sh, tag h2c_s4) with current rtl/h2t, rerun gate-level tests, then PnR.
  eqy: h2d_bad negative control done (7,292 unproven = the broken flops, as intended, 30 h); equiv_rtl running.
  Owner decisions open: H2T target manifest at 62.5 MHz (★, new board target), boot-mode pin, P7 TO VERIFY items.
- **2026-12-19 later (Claude):** H2C resynthesized on current RTL (h2c_s4, e6ab15b: 0.942 mm2, 11,334 flops, TT +12.64);
  RTL + gate-level H2C tests PASS on it (929eab3); scan on h2c_s4 11,334 cells, flush PASS (3371349). h2c_c4 (h2c_s4,
  Caravel-fit 2904x3507, no keep-outs) global route 0 overflow (b686051); detailed route running
  (`run_h2c.sh h2c_c4 route`). h2c_c3b (stale h2c_s3) detailed route stopped at iteration 4 (~50k violations), kept.
  For reference H2's routes: only k5j (with keep-outs) reached 0 violations (25 iterations); k5a/k4/p860x590 were
  OOM-killed (exit 137), k6 ended at 12,973. If h2c_c4 does not converge: add H2-style keep-outs (run_ko_h2c.sh).
- **2026-12-19 afternoon (Claude):** H2T 62.5 MHz rebuilt from clean main 2dd5595 (H2T5_K4_62_main, same timing; 41
  inputs hash-bound, 3f14c5e). Draft target `v2/docs/proposals/H2T_TARGET_62_DRAFT.md` (not a manifest; waits for owner
  approval + board run). H2T-6 merged (4e9a506, 562588e Codex; 4dc8a8d Claude rerun): board-level SIM through the PL
  wrapper PASS, IRQ self-test `v2/verify/h2t/board_irq/` PASS; B9 is not a K4 workload (SEQ_CERT 0; H2T halts on the
  CERT port stores, h2t_arch §2 item 2). H2C h2c_c4 detailed route pass 1 reached 6 violations, antenna diodes inserted,
  pass 2 running.
- **2026-12-19 owner approved the H2T target (核准).** ADR-0035; manifest `v2/contracts/fv2-pynq-h2t-k4_62.target.json`
  written by `v2/scripts/make_target_manifest_h2t.py` at 6386e69 (63 bound files + bit/hwh, status APPROVED_PRE_BOARD,
  verify OK, tampered copy FAIL, K4_75 verify still OK). Next for this target: H2T bundle wrapper (non-pinned) and the
  board run (owner + board + new key) -> receipts -> status APPROVED.
- **2026-12-19 evening (Claude):** h2c_c4 detailed route was OOM-killed at 6 GB in the post-antenna re-route (receipt
  `p5_h2c_route_c4_oom_20261219T091953Z`, kept); h2c_c4j restarted with the H2 k5j antenna recipe at FV2_MEM=9000m
  (`v2/asic/h2c/flow/run_route_variant_h2c.sh`, ~8 h+). H2T bundle maker `v2/verify/h2t/make_bundle_h2t.py`; bundle
  `../data/derived/board/bundles/H2T62_speech_test` (program/stream byte-identical to K4_75_speech_test; record cd2a3a3);
  PC dry-run (`v2/verify/board/test_host_dryrun.py`) running, slow (full 12,000-hop oracle). Bit difference explained:
  only the 6-byte header build time (8899311). Codex task `v2/docs/handoff/codex_task_h2c_signoff_params.txt`
  (worktree wt-h2cso, branch codex/h2cso): FV2_PPA/FV2_TOP env for the H2 ECO/signoff scripts so they run on H2C after
  c4j; verify H2 defaults unchanged before merging.
- **2026-12-19 night (Claude): H2T board run PASS, target fv2-pynq-h2t-k4_62 now APPROVED (manifest v2).**
  Owner made the board available and logged in to Jupyter (http://192.168.2.99:9090); the old board key stays revoked.
  Run 1 by the owner (`v2/verify/h2t/board_run_h2t.ps1`, a62e4cd); runs 2-4 by Claude in the Jupyter terminal
  (9943863, e59fe7f): C08 380d3327 = SIM, IRQ 0x600D0007 halt 9 = SIM, 30-min stress 1,398,000 windows / 699 segments /
  0 mismatches (receipts outside Git: `../data/board_runs/h2t_stress/`, EXTERNAL.txt). Codex h2cso merged as ae899cc
  (FV2_PPA/FV2_TOP env for H2 ECO/signoff; H2 SDC identical). Manifest generator 80e8693, manifest at the next commit
  (77 bound files incl. board receipts; K4_75 verify still OK). Open: restore the 1.0 demo overlay on the board (not
  done; ask the owner), optional cleanup of /home/xilinx/fv2_h2t and jupyter_notebooks/fv2_h2t on the board.
- **2026-12-19 late:** owner: no demo-overlay restore needed; board scratch dirs /home/xilinx/fv2_h2t and
  jupyter_notebooks/fv2_h2t deleted (owner approved; all evidence already on the PC; the extra non-evidence run
  receipts_20260930T102758Z.jsonl went with them). H2T manifest 0404403 relayed to the ecosystem session (owner's
  instruction). Docs 6b1835f (STATUS, INDEX, H2C datasheet). Still open owner questions: boot-mode pin, P7 TO VERIFY,
  mgmt C SDK names. E54/E56 wait for H2C (owner agreed).
- **2026-12-19 late, owner delegated the open questions ("都你決定"):** ADR-0036. Boot: software select, UART at
  reset, WB by CTRL, no strap pad (no RTL change). Management firmware uses the Caravel C API names (checked online;
  main.c now uses LogicAnalyzer_*; check_wb.py PASS). P7: PACKAGE.md has the WLCSP 6x10 ball for every row,
  BOARD_SPEC.md the documented rails/clock/GPIO/reset values; QFN-64 map, sequencing, ramp, clock jitter and BOM
  availability still TO VERIFY. Open owner questions: none.
- **2026-12-19 late, open items closed (owner: "不確定的都要弄好"):** ADR-0036 update. Caravel firmware API read from
  source (fixed an LA output-enable mask that the first edit had inverted); QFN-64 pin column from the efabless
  breakout symbol; reference-board practice for power/clock/reset/flash; every BOM part checked on manufacturer
  pages (W25Q32JVSSIQ is NRND at Winbond -> W25Q32RVCSJM, same pinout); KiCad 10 ERC 0/0 after two footprint-name
  fixes. Left: bench-only items (need chips and a built board). Next: H2C route c4j -> antenna -> signoff -> Caravel.
- **2026-12-19 mgmt firmware compiled:** `v2/bringup/mgmt/build_caravel.sh` builds main.c against efabless
  caravel_mgmt_soc_litex 503eda0 (sparse clone in E:/Codex/Fault_V2_Diamond/data/ext, outside git) with WSL GCC 13.2;
  -Werror clean, links with crt0_vex/sections.lds, run mgmt_caravel_cc_20261219T144055Z_00a97d7. Next possible step:
  run the ELF on a VexRiscv/Caravel simulation (needs the full caravel repo, multi-GB).
- **2026-12-20 H2C c4j route finished (ROUTED, not signoff):** DRT 134,047 -> 8 at iter 60 (7 met1/met2 Shorts + 1 met1
  spacing in 1064..1094 x 2327..2360 um, 10 nets); antenna 1,843 nets / 2,827 pins (GRT jumper-only, DRT antenna repair
  off); pre-signoff STA nom tt: setup WS +9.60 ns, hold WS -0.55 ns (hold fix needed, as H2 so2). GDS written by
  magic stream-out; the flow then stopped at KLayout render ("multiple top cells", a preview step). Note for signoff:
  check the top-cell count of the stream-out GDS. ECO r1 (`v2/asic/h2c/flow/eco_c4j_r1.sh`) started: frozen DRT
  odb `inputs/h2c_c4j_drt60_frozen.odb` (sha256 1d8202df...), clears the 10 marker nets, diode-only margin 0, 64 iters.
  Next: diode-only rounds (`eco_ant.sh`) to DRC 0 / antenna 0, then `h2c_so1.sh <round>`.
- **2026-12-20 Codex results (verified, merged):** a401978 `v2/docs/datasheet/fill_impl.py` fills the H2C datasheet
  between `<!-- IMPL:BEGIN/END -->` from a routed verdict/metrics JSON (3/3 tests vs H2 so2 fixtures). ccfae13 H2 RC
  scripts take FV2_PPA/FV2_TOP via `rc/rc_env.sh` (H2 defaults unchanged, test_rc_h2 OK) plus
  `v2/asic/h2c/signoff/h2c_rc1.sh` / `h2c_so2.sh` (not run yet; test_params 4/4). Codex 1c35238 on branch
  codex/h2c-eqy2 (worktree wt-h2ceqy, stacked on codex/p1eqy) adds the H2C eqy cases h2c_rtl / h2c_rtl_bad (3/3 tests,
  not run); merge after the H2 eqy run in wt-p1eqy finishes (equiv_rtl, equiv_rtl_bad still running).
  Order after ECO: h2c_so1 -> h2c_rc1 (hold) -> h2c_so2 -> fill_impl.py -> eqy h2c_rtl/h2c_rtl_bad.
- **2026-12-20 owner: E52 and E53 removed from scope** -> ACCEPTANCE.csv status WAIVED (HUMAN WAIVER, reviewer owner,
  like E07). Closure = H2C P5-P8 + E54/E56; E54 counts the non-waived E rows. R02-R04/R07 NOT_SUPPORTED stay as
  negative results; R06 stays PARTIAL. H2C ECO r2 running (`v2/asic/h2c/flow/eco_c4j_r2.sh`, from r1 iter 41, 139 nets).
- **2026-12-20 ecosystem request (owner: H2C counts toward ecosystem INT05 PPA, class ROUTED):** when P5-3, P6 and P8
  land, the handoff entry must list (1) the commit, (2) the raw report paths (STA per corner, psm IR/EM, power), and
  (3) the sha256 of each file. Ecosystem recomputes from the raw files and does not use our summaries. If SS fails at
  25 MHz, say so plainly; it becomes a listed limitation.
- **2026-12-20 R06 PASS** (owner accepted the restricted ASIC wording after the Codex audit, f57a402/1d92346): efficiency objectives only, 1.20x area / 1.25x power stated, energy ASIC_ESTIMATED. EV-R06-ABL in INDEX.
- 2026-12-20 | G10b ADR-0037 harness merged (Codex ce70df3, verified 8/8) | models selected b2c1022 | next: owner registers ADR-0037, then SIM gate (xsim), stage-2 freeze, frozen run; board 100k windows by ecosystem.
- **2026-12-21 G10b (O07) SIM done.**
  - Registered and frozen: ADR-0037 registered; stage-2 freeze 0353f7b; gate 24/24 exact.
  - Frozen run 45d8032, 720/720 cells:
    - G10b-R SUPPORTED, B6/B10 18.69x.
    - G10b-J NOT_SUPPORTED, B7/B10 0.84x at the registered primary hop 32. The ratio rises with the hop to 1.59x at flat hop 256. No post-hoc cell change.
  - Fold-10 accuracy, evaluated once (1832054, eval.py test refuses a second run): flat s1 INT8 67.68% [65.6, 69.6], gap s2 67.77%.
  - Report: `v2/benchmarks/g10b/G10B_REPORT.md` (536dc91).
  - Codex audit running on codex/g10b-audit (wt-g10baudit, brief codex_task_g10b_audit.txt). Verify it, then merge.
  - LAB11 speech supplement (90 cells) running from wt-g10brun (detached; it needs a clean tree).
  - Open:
    - G10b-X board run: streams in `data/derived/g10b/board`, 2,198 records. Needs the owner and ecosystem.
    - Energy: waits on the instrument decision.
- **2026-12-21 H2C ECO.** r2 plateaued at 379, worse than r1 259. Both rounds' violations sit in two met1 hotspots (u_dmem bank data, x 1058-1151 / y 2245-2412; and x 1788-1811 / y 1812-1832).
  - r3 (`v2/asic/h2c/flow/eco_c4j_r3.sh`, 4773a64): placement ECO on r1 iter 41. Cells padded by 2 sites with 25 um displacement (the 10 um attempt failed DPL-0036 on 26 diodes; log kept). 468 + 4 cells moved, 555 nets cleared, then DRT.
  - If r3 plateaus above 259, next step: a wider box or pad 3.
- **2026-12-21 owner decisions (13:00):**
  - Speech LAB11 supplement cut to 15 cells: `speech_supplement.py --units 5` (4e4cee6), using the first 5 units in G10 order, output in `data/derived/g10b/speech_supplement_subset/`. Running from wt-g10brun at 9fcd36c. The 2 finished B6 cells were reused.
  - H2 eqy equiv_rtl stopped: equiv_induct could not close. Of 3,378 cells tried, 1,274 were proven and 2,104 failed; the log then stalled for 19 h while WSL swapped. Kept as a failed run (wt-p1eqy 6679f78, STOPPED.md); the equiv_h2d_bad control is also recorded there. The eqy launcher was committed (be79917).
  - New method: register-correspondence CEC (brief `codex_task_p1eqy_rc_cec.txt`, Codex running on codex/p1eqy). Verify the method and run it before merging codex/p1eqy and codex/h2c-eqy2.
- **2026-12-21 P1 eqy H2 RTL -> s1 PROVED (RC-CEC).**
  - Result: 7,292 flop pairs, 0 unmatched, 8,457/8,457 cones, 0 FAIL, 0 TIMEOUT. The control is CONTROL_DETECTED.
  - Commits: Codex 40d9687, merged as 060fc41; evidence 24c367c; PRESILICON_PLAN 0a9520c.
  - Together with s1 -> so2 (178/178), this closes RTL -> routed netlist for H2.
  - codex/h2c-eqy2 (old eqy partition cases for H2C) was merged as 7e541e1 and has not been run. For H2C, adapt rc_cec.py: FV2_TOP fault_v_h2c_top, the H2C s1 netlist, and the expected pair count read from the run.
  - Worktrees wt-p1eqy and wt-h2ceqy were removed.
  - The WSL .wslconfig 24 GB change still waits for ECO r3 to finish.
- **2026-12-21 owner: energy measurement dropped from O07** (not recorded in ADR-0037, which is hash-locked by the G10b registry; recorded in G10B_REPORT and here). O07 left for ecosystem: G10b-X board run, paired board timing, recompute (see `v2/docs/handoff/ecosystem_o07_g10b.md`).
- **2026-12-21 G10b board tooling merged** (3fe49b2, Codex a4b4c93; relay-only, 3 parts; tests 3/3; real bundles built with K4_50 bit d2ac044e). Sent to ecosystem with commands; owner approved the board run (via ecosystem). Receipts come back as G10b-X / paired BOARD_MEASURED evidence.
- **2026-12-21 owner: O07 and LAB11 -> PASS** ("改"). The rows live in the ecosystem ACCEPTANCE; the decision was relayed to the ecosystem session. Basis: G10b-X SUPPORTED on the board (3b79424), LAB11 counters (ECG 720 + speech 15), third domain with 30 patients; energy dropped; G10b-J NOT_SUPPORTED is a registered negative result. O07 is closed on the hardware side.
- **2026-12-21 22:40 P5-1 handed to Codex (owner).** ECO r3 stopped by hand at iter 29 (988; best 817 at iter 26; 885/988 in x 1050-1150 y 2200-2450). WSL restarted at 24 GB + 8 GB swap (owner approved stopping localai-native and ollama). Codex owns P5-1/P5-2 end to end: brief v2/docs/handoff/codex_task_h2c_hotspot.txt (08e0c2f), worktree wt-h2chot, branch h2c-hotspot, log codex_runs/h2chot.log. Progress: v2/asic/h2c/flow/HOTSPOT_STATUS.md on that branch. Next after DRC 0 + antenna 0: P5-3.
- **2026-12-21 23:50 Codex H2C round 1 merged (cd19187):** best r20 = 221 native / 228 standalone (from r1/42 249/262), 193 in the DMEM bank 2/5 corner; verified hashes and counts. Not 0. Round 2 launched (brief codex_task_h2c_hotspot2.txt 2a4ac70, wt-h2chot2, branch h2c-hotspot2, log codex_runs/h2chot2.log): joint reroute of the 41-net component, floorplan/channel fallback, no stop before 0. Note: the local branch named main is unrelated; compare against research/fault-v2-diamond.
- **2026-12-22 00:15 Codex H2C round 2 hit the usage limit** (resets 01:28). Merged f892c2e: 3 joint-reroute trials, no surviving edit; r27 full reroute with GRT channel derating running in WSL container fv2h2c-r27 (iter 0 137,628). Round 3 auto-launches 01:31 (brief codex_task_h2c_hotspot3.txt f86b9cc, wt-h2chot3, log codex_runs/h2chot3.log) and takes r27 over.
- **2026-12-22 01:45:** round-3 launch at 01:40 hit the Codex limit again (resets 06:30). r27 had died when the WSL VM shut down after Codex exited; kept as runs/h2c_r27_killed, rerun by Claude (identical r27.tcl). Hidden keepalive wsl process (sleep infinity) started so the VM stays up. Codex round 3 relaunch scheduled 06:32.
- **2026-12-22 13:15 Claude took over P5-1/P5-2 (Codex limit until 12-27).** r38's last short fixed by hand (r42, swap_c4j.py); diode round 2 = r43, looped by v2/asic/h2c/flow/ant_loop_c4j.sh until DRC 0 + antenna 0. Then: freeze final.odb, empty clear list, run_eco_h2.sh h2c_c4j 4 ... 64 0, h2c_so1.sh 4. Parallel: H2C RTL -> s4 netlist CEC (rc_h2c.py; control CONTROL_DETECTED p1_eqy_rtl_bad_20261222T044938Z_543018c; proof running p1_eqy_rtl_20261222T045207Z_6dc0a4e). Wishbone budgets added to gen_signoff_sdc.py (15416dc). See HOTSPOT_R4.md round 4.
- **2026-12-22 13:55 P5-1 and P5-2 DONE:** native DRC 0, antenna 0, ECO round 4 (HOTSPOT_R4.md round 4, a98aa31). Stub router hook_c4j.sh replaces repair_antennas + DRT rounds (minutes instead of hours). P5-3 so1 running: h2c_so1.sh 4, logs in ppa/h2c/h2c_c4j/signoff/logs.
- **Owner 2026-12-22 on routing:** no fixed violation threshold (a 1,000 rule was given and withdrawn). Work as in P5-2: watch the run, find the cause when it slows, repair by hand, keep clean wires.
