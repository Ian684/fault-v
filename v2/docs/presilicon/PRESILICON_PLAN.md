# Fault-V 2.0 pre-silicon engineering track (plan, 2026-12-11)

Source: the user's roadmap `Fault-V_PreSilicon_Engineering_Roadmap.md` (2026-12-11, written against the public 1.0 README)
and the user's direction "極限接近實際製造". This file maps that roadmap onto 2.0 as it stands, and orders the work.
It adds work on top of the spec gates G9-G12; it never lowers them, and nothing here is evidence until a run under
`v2/evidence/runs/` backs it. Evidence classes stay separate (SIM, THEORETICAL, SYNTH, ROUTED, BOARD_MEASURED,
ASIC_ESTIMATED); a missing model makes an item BLOCKED, never a scaled guess (roadmap §3: no TT x factor as SS/FF).

Rules for this track:
- H2 (the G9 core) is the frozen baseline. DFT, harness and any RTL feature land as **variants** (H2D, H2C, ...) with
  the 1.0/2.0 regressions re-run; the baseline is not edited to add them.
- Downloads, paid fabrication (PCB, shuttle), board time and anything sent outside need the user's approval first.

## 1. Where 2.0 already is (audited 2026-12-11, not the 1.0 README)

| Roadmap item | 2.0 state | Evidence |
|---|---|---|
| RV32I + custom ISA, INT8 numeric contract | done; core `v1_zmmul_p` = 1.0 RV32I + Zmmul + 12 custom-0 | G2-G7 reports, `contracts/fv2-pynq-k4_75.target.json` |
| Hardware multiply (roadmap "RV32M") | Zmmul (MUL family) done; no divide | ADR-0019 |
| Fair baselines (roadmap Phase 2 table) | G10 registers B0-B10 incl. PicoRV32 (B4) and CV32E40P (B5/B5P) | ADR-0024..0028, frozen run in progress |
| Formal | riscv-formal 42 PASS (bounded), engine/ring/stale-completion proofs, mutants | ADR-0017, ADR-0020, E20 |
| Reference-model differential | independent Python ISS; Spike 1.1.1-dev now available locally (the ecosystem's build, see TOOLS.md), not yet used in a 2.0 receipt | E02 doctor, `verify/isa` |
| FPGA board | K2_50/K3_50/K4_75 12,000 windows 0 mismatch; 30-min stress | G08_REPORT |
| Firmware/ABI/compiler | fv2-abi-v1, `runtime/fw`, `tools/fv2c.py` | ADR-0029 |
| CSR / interrupts / exceptions | **none** in H2: illegal opcodes go to the 1.0 fault halt; no CSR file, no traps. Owner's decision (2026-12-11, corrected the same day): add them as variant **H2T** (P4b), never in the H2 baseline | `rtl/v1_zmmul_p/decoder.sv` |
| Physical core | H2 routing in G9 (k5j: DRT 0, antenna repair running) | `asic/h2/G9_ROUTING_HANDOVER.md` |

## 1b. Progress (receipts under v2/evidence/runs/, local)
| Date | Item | Result | Receipt |
|---|---|---|---|
| 2026-12-11 | P4b stage 0: H2T architecture spec v0.1 | written, sent to the ecosystem for review | `v2/spec/h2t_arch.md` (5502da2) |
| 2026-12-11 | P1 Verilator -Wall lint of the H2 RTL set | 0 errors, 170 warnings triaged; finding: the ASIC top leaves the stream port unconnected (P5 input) | `p1_lint_20261211T090342Z_5502da2/TRIAGE.md` |
| 2026-12-11 | P1 riscv-arch-test 3.9.1 rv32i_m/I + M, H2 RTL (xsim) vs Spike | 36 PASS; div/divu/rem/remu halt ILLEGAL as required for Zmmul; 7 NOT_RUN (beq/bge/bgeu/blt/bltu/bne/jal images exceed the 16 KiB IMEM; branches stay covered by G3 isa_diff and riscv-formal); ALU-carry mutant fails add-01/addi-01 (negative control) | `p1_archtest_20261211T091108Z_19e73cd/` |
| 2026-12-17 | P1 the 7 oversized arch tests, split into 147 parts that fit the IMEM (`verify/p1/archtest/split_tests.py`), H2 RTL vs Spike | 147/147 PASS; all blocks of beq/bge/bgeu/blt/bltu/bne and 29/32 of jal; 3 jal cases alone exceed 16 KiB (NOT_RUN) | `p1_archtest_split_20261217T075608Z_919cb29/` |
| 2026-12-17 | P1 CDC/RDC argument (H2) | one clock, every async input synchronized (uart_rx, gpio_in 2 flops; reset_n 3-flop async-assert/sync-release), one synchronous reset domain; written argument, no CDC tool | `asic/h2/CDC_RDC.md` |
| 2026-12-17 | P1 SRAM 1rw1r same-address port conflict (H2) | unreachable: eng_owns excludes CPU/loader, S_FILL runs no job, engine OVERLAP check (G2 P6), next job only when idle; no SoC-level assertion yet | `asic/h2/SRAM_PORT_CONFLICT.md` |
| 2026-12-17 | P6 so2 timing margin against metal-fill capacitance (SPEF caps x1.1/1.2/1.5 with raw/x1.0 controls; net-delay derate x1.1-2.0; P3 corners) | SS/45 ns setup tolerates about +6.5 % C, FF hold about +9.4 % (-0.001 ns at x1.1); TT positive at x1.5; fill itself not extracted (GDS-only); owner items in RESULTS.md | `p6_fillmargin_so2_20261217T115259Z_0c2a91/`, `asic/h2/signoff/fillmargin/RESULTS.md` |
| 2026-12-17 | P6 peak power, windowed gate-level activity (so2, C08 speech, TT nominal RC) | 1,000-cycle windows 41.54–43.24 mW (mean 42.18 = E45 active average); 50-cycle windows in the busiest one peak at 43.78 mW (+3.8 %); SRAM macros a constant 25.17 mW; functional sim (no glitch), window averages, not di/dt | `asic/h2/signoff/power/peak/RESULTS.md` |
| 2026-12-17 | P6 test-mode (scan shift) power, estimate | about 101 mW at 25 MHz with 50 % toggle activity (E45 activity sweep, so2, TT) vs about 41 mW functional; ASIC_ESTIMATED, H2D itself not routed | `evidence/g9/so2/power/power.log` (PW_ACTIVITY 0.5) |
| 2026-12-18 | P6 SS operating point with fill margin (SS max RC, periods 46/47/48 ns, caps raw/x1.0/x1.2/x1.5) | setup slack grows 0.5 ns per ns (half-cycle path): x1.2 needs about 47.3 ns; 48 ns gives +0.37 ns. Decided: SS stated at 48 ns (20.8 MHz) with fill margin, TT/FF stay 40 ns; hold margin >= 50 ps required at the next H2 PnR, no G9 re-signoff now | `p6_fillmargin_ss47_20261218T025157Z_3d7ca1/`, `asic/h2/signoff/fillmargin/RESULTS.md` |
| 2026-12-17 | P4b H2T-2: RV32M divide, U-mode, PMP (Claude; c4f6f1a, bd0d7f6, 5722224) | directed 15/15, divider 200,576 vectors, PMP 50,000 vectors vs reference, arch M div/rem PASS, C08 cycle-identical; D_max 23; CPU 252,719 um^2 (H2T-1 202,870); regression 13/15 suites PASS, isa/arch rc=1 only from expected H2-vs-H2T differences (arch split 147/147); formal 48/48 (all 8 M instructions under ALTOPS) + CSR 33/33, MUL and DIV mutants caught; details in `verify/h2t/RESULTS_H2T2.md` | `h2t2_*` |
| 2026-12-18 | P4b H2T-3: PLIC (8 sources), MEI, software nesting, UART RX, GPIO change flags; spec v0.3.4 (Claude; 788e25e) | directed core3 9/9 (PLIC tie mutant caught); full regression: core/core2/div/pmp/directed/soc/cert/legacy/jobs/fw x3/arch split PASS, isa/arch rc=1 only from the known H2-vs-H2T differences; C08 258,532 and B9 668,298 cycles identical to H2; formal not rerun (CPU unchanged); details in `verify/h2t/RESULTS_H2T3.md` | `h2t3_*` |
| 2026-12-18 | P5 H2C Caravel prep (Codex, verified by Claude; a0eff1f, a3224aa) and P8 datasheet draft (Codex; 7404ef6) | wrapper/pin map/LA/CDC/floorplan/config DRAFT, Verilator lint of wrapper + H2 RTL shows only the known stream-port items; clock fixed to 40 ns; datasheet numbers spot-checked against sources | `asic/h2c/`, `docs/datasheet/` |
| 2026-12-17 | P1 post-route GLS with SDF, so2 netlist, so2 stream (24 words) (**superseded 2026-12-23**: no wire delays) | TT 40 / FF 40 / SS 45 ns PASS, 0 timing violations; SS 40 ns fails with setuphold violations as STA (−2.0 ns) predicts (positive control); xsim applies SDF values 1000× too small, so values are scaled ×1000 (measured; earlier TT/FF PASS superseded); SRAM timing not annotated | `asic/h2/signoff/sdf/RESULTS.md` |
| 2026-12-21 | P1 eqy H2 RTL vs s1 (post-synthesis) by register correspondence + ABC (`asic/h2/signoff/eqy/rc_cec.py`, `RC_CEC.md`) | **PROVED**: 7,292 flop pairs, 0 unmatched either side, 8,457/8,457 cones (6,726 strash, 850 strash+dch+fraig, 881 structural), 0 FAIL, 0 TIMEOUT; control flips one gate (FAIL with replayed cex) and renames one flop (exactly one pair unmatched). Combined with s1 vs so2 (178/178, `RESULTS.md`) this closes RTL -> routed netlist. Limits: two-state, equal initial state assumed (no power-up/reset-convergence or X claim); gold is also Yosys-synthesized, so a shared front-end bug is outside the check. The whole-design equiv_induct run was stopped (kept, `STOPPED.md`) | `p1_eqy_rc_cec_20261221T052048Z_e7a5a26/`, `p1_eqy_rc_cec_bad_20261221T051920Z_71da028/` |
| 2026-12-13 | P2 full-macro ngspice transient (2 KiB 1rw1r, TT) | ⚠ not feasible on this host: two full runs (c3c4d6c, ea9d783) were killed by reboots after ~9 h and ~36 h with empty logs; bounded probes (60 min each: default sparse, KLU; 40 min: KLU+UIC; 40 min: PDK `spinit` = ngbehavior hsa + skywaterpdk + KLU, 4 threads) never left circuit setup (last line `option SCALE`), so not even 0.5 ns was simulated. The cross-check against the shipped TT liberty is NOT_RUN; the shipped OpenRAM liberty stays the only SRAM timing source and is reported as vendor characterisation, not our measurement. Next if revisited: a column/bitcell slice testbench (different netlist, reported as such) or a bigger machine. | `p3_sram_spice_*_ea9d783/KILLED.txt`; probe logs `~/spice_probe` (WSL) |
| 2026-12-22 | P1 eqy H2C: RTL = `h2c_s4` = routed core r106, and core + wrapper RTL = wrapper netlist | **PROVED**: 12,565/12,565 cones twice, 350/350 wrapper points and 80,505 core cells identical; every control found | `p1_eqy_rtl_20261222T065322Z_b23ff1d/`, `p1_eqy_route_20261222T122311Z_e7b5f99/`, `p5_h2c_signoff_ws3_20261222T222343Z_3082211/equiv.json` |
| 2026-12-22 | P3 H2C corners (SRAM model TT), core and wrapper, plain and with a 5 % derate | setup, hold and cap met in all nine; 324 slew markers on SRAM pins at SS (0.04 ns range of the TT model) | `p5_h2c_signoff_so3_20261222T142706Z_782b713/pvt/`, `p5_h2c_signoff_ws3_20261222T222343Z_3082211/pvt/` |
| 2026-12-22 | P4 stuck-at ATPG on H2D and H2C, own generator | 99.35 % / 99.33 % fault coverage with controllable SRAM outputs, 92.67 % / 94.33 % without; scan-off equivalence of H2C PROVED; scan is not in the layout | `p4_atpg_20261222T135713Z_c192521/`, `p4_h2c_scan_off_equiv_20261222T135940Z_522c1a6/` |
| 2026-12-22 | P5 H2C core, routed, timing repaired, signed off (so3; so2 failed and is kept) | **PASS** at 25 MHz TT: setup +10.663, hold +0.196 ns, DRC, antenna, LVS 0, fill screens pass | `p5_h2c_signoff_so3_20261222T142706Z_782b713/` |
| 2026-12-23 | P5 Caravel wrapper, sign-off ws3 (ws1 failed on 321 floating pins, ws2 on supply rings without a connection; both kept) and precheck | **PASS**: setup +10.483, hold +0.197 ns. Precheck 12 pass, `openram_sram_check` and `klayout_beol` FAIL (both the OpenRAM macros), not run: oeb | `p5_h2c_signoff_ws3_20261222T222343Z_3082211/` |
| 2026-12-22 | P6 H2C power, IR, EM on so3 with a gate-level speech run | 50.64 mW during inference, 48.78 mW waiting; static IR 0.461 mV in the core, 3.39 mV in the wrapper; average EM at most 15.2 % of the limit in the core, 59.7 % in the wrapper (every via counted as one cut) | `p6_h2c_gls_gate_20261222T123247Z_85e947/`, `p5_h2c_signoff_so3_20261222T142706Z_782b713/power/`, `p5_h2c_signoff_so3_20261222T142706Z_782b713/em*/` |
| 2026-12-23 | P1 post-route GLS with SDF of H2 so2, repeated with wire delays | TT 40, FF 40 and SS 45 ns **PASS** (24/24 words, 0 violations); SS 40 ns gives no output, as STA predicts (−2.00 ns) | `asic/h2/signoff/sdf/RESULTS.md` |
| 2026-12-23 | P1 post-route simulation of H2C so3 with delays (SDF), speech model, 4 hops, 25 MHz | TT, FF and SS **PASS**: all outputs right, 0 timing violations; controls at SS fail as they must: 30 ns gives 6 violations (first hop wrong or missing), 20 ns gives no output; xsim ignores INTERCONNECT, so wire delays are folded into the receiving cells (`h2/signoff/sdf/wire_delays.py`) and checked by a probe; SRAM pins not annotated | `p1_h2c_sdf_tt_nom_20261222T185543Z_eb4179/`, `p1_h2c_sdf_ff_min_20261222T185423Z_840fe5/`, `p1_h2c_sdf_ss_max_20261222T185304Z_a0b090/` |
| 2026-12-23 | P8 datasheet and limits of H2C from the sign-off receipts | written | `docs/datasheet/H2C_DATASHEET.md`, `docs/datasheet/LIMITS.md` |
| 2026-12-23 | P5 OEB check and electrical rule check of ws3 (cvc_rv 1.1.7) | `oeb` **PASS**, 38 pads without a warning. Electrical rule check: 3,584 floating inputs with the official supply file, all behind the outputs of the 18 black-boxed SRAMs; 0 with those outputs declared as driven. Five controls found | `p5_h2c_precheck_cvc_20261223T001512Z_99eea7/` |
| 2026-12-23 | P5 Magic rule check of ws3, ChipFoundry's optional `magic_drc`, style `drc(full)` with the latch-up tap distances LU.2 and LU.3 | **FAIL**, 2 markers of met4.5b beside the PDK's abstract of an SRAM; 0 at both places with the SRAM as drawn, 0 for every other rule. Three controls found | `p5_h2c_magic_drc_20261223T003305Z_aeb65d/` |
| 2026-12-23 | P5 design freeze of H2C | **FINAL**: core so3 and wrapper ws3 kept as a finished study with OpenRAM, pin map and pad modes approved by the owner; tag, archive of 29 files, rules for later changes | `docs/research/ADR/ADR-0039-h2c-final.md`, EV-P5-H2C-FREEZE |

## 2. Local tool and model inventory (2026-12-11)

Present: LibreLane image (OpenROAD 2026-02-17, Yosys 0.62 + eqy/sby, Magic 8.3.623, Netgen 1.5.316, KLayout,
Verilator 5.044, Icarus); sky130A `8afc8346`: sky130_fd_sc_hd libs for ss/tt/ff (13 corners), ngspice device models
(`libs.tech/ngspice`, corners), **SRAM macro SPICE netlist** (`sky130_sram_macros/spice/sky130_sram_2kbyte_1rw1r_32x512_8.spice`),
SRAM mag/maglef, `sky130_ef_io` / `sky130_fd_io` pads (gpiov2 wrapped, supply, corner, filler).
SRAM liberty: **TT 1.8 V 25 C only**.

Missing (need the user's download approval): ngspice binary, OpenRAM (characteriser), AUCOHL Fault (ATPG/fault sim),
cocotb, riscv-arch-test, Caravel `user_project_wrapper` template + mpw_precheck, KiCad (board). All approved and installed
2026-12-11 (TOOLS.md). Spike needs no download: the ecosystem's build is used read-only.

## 3. Work items (status: TODO unless noted; ⚠ = limited, reported as such)

### P0 spec gates first
- G9 core signoff at 1.0 parity (E41-E45), G10 report (E11, E46-E49, R01-R05). In progress.

### P1 functional and equivalence (SIM / formal)
- Verilator lint of the taped-out RTL set, waivers listed.
- eqy: RTL vs synthesized netlist vs post-route netlist (diodes/fill/taps stripped).
- riscv-arch-test rv32i + Zmmul subset on the RTL; Spike (`--isa=rv32im_zicsr --priv=m --log-commits`) and the Python ISS
  as two independent references. Spike is run read-only from the ecosystem tree; its sha256 goes in every receipt.
- Post-route gate-level simulation with SDF (std-cell ss/tt/ff; SRAM TT-only ⚠) running the real firmware + G10 windows.
- X-propagation in 4-state GLS; reset sequencing tests; deadlock (DMA/CPU/bus) bounded proofs extended.
- CDC/RDC: single clock and one reset domain on the core; write the argument down; the harness adds domains (P5).
- Constrained-random instruction and stimulus tests (cocotb + Spike/Python ISS scoreboard), functional coverage model
  (instruction classes, custom-0 ops, hazards, stream/feed states, error paths), code coverage (statement, branch,
  toggle, FSM; Verilator coverage) with closure targets and the uncovered items listed.
- SRAM 1rw1r port-conflict behaviour (same-address read/write on the two ports) checked against the macro model and
  shown unreachable or handled in the SoC.
- Regression runner: one script that re-runs P1 suites and records receipts (local; no CI service).

### P2 SRAM (the largest gap)
- ngspice characterisation of the 2 KiB macro from its SPICE netlist: read/write delay, setup/hold, leakage, read/write
  energy at ss_100C_1v60 / tt_025C_1v80 / ff_n40C_1v95; liberty for those corners (OpenRAM char or own scripts).
  Cross-check the TT result against the shipped TT liberty before trusting the others. Monte Carlo only if the
  statistical models allow; otherwise BLOCKED.
- March C- test (owner's decision 2026-12-11): written and run by the ecosystem with FaultSDK
  (`fault-v-ecosystem/examples/v2-march-c`, on FaultSim and the 2.0 RTL, with injected stuck-at / transition / coupling
  faults as negative controls; board run in the next board session). The hardware track writes no March C- firmware of
  its own and cites the ecosystem receipt here (commit + receipt path + hashes) when it exists.
- Optional hardware MBIST controller: a hardware variant together with DFT (H2D, P4), separate from the March C- firmware.

### P3 timing
- STA matrix: std-cell ss/tt/ff x RC min/nom/max with OCV derates; max-trans/cap/fanout, recovery/removal, min pulse,
  unconstrained paths, false/multicycle audit. SRAM non-TT arcs from P2, else that corner is BLOCKED (not passed).
- Functional-mode and test-mode (scan) STA run separately; clock-gating checks if any gating exists.
- Multi-corner **optimisation**, not only analysis: repair setup/hold across the worst corners in P&R (ECO), then re-sign.

- **Status 2026-12-17 (analysis on H2 so2; `asic/h2/signoff/pvt/`, evidence `evidence/g9/so2/pvt/`):** std cells tt/ss/ff x
  RC nom/min/max, SRAM TT in every corner (the macro has only a TT 1.8 V 25 C liberty, so SS/FF with SRAM are BLOCKED until P2
  gives non-TT arcs). No OCV derates yet.
  - TT: 25 MHz clean (setup +8.40, hold +0.137 ns). OpenROAD's built-in STA also reports 8 pins over max cap at RC max by
    <= 0.0009 pF (limit 0.13 pF) that the sign-off OpenSTA 3.1 run (sta310) passes; recorded, to be removed in the next
    physical iteration.
  - SS 100C 1.60 V: 25 MHz setup -2.00 ns (TNS -39.3 ns, RC max); 22.2 MHz (45 ns) setup +0.50 ns; hold +0.55 ns;
    max slew 8,774-14,486 and max cap 857-1,424 violations (electrical, not fixed by a lower clock).
  - FF -40C 1.95 V: setup +12.25 ns, hold +0.0018 ns at RC max (positive but no margin).
  - Decision: multi-corner **optimisation** (SS slew/cap repair, SS clock target, FF hold margin) is done on the taped-out
    core H2T (P4b/P5), which is re-implemented anyway; H2 keeps its TT G9 sign-off. P3 is therefore PARTIAL.

### P4 DFT (variant H2D)
- Scan insertion (OpenROAD `insert_dft`, sky130 sdf flops), stitching, test-mode STA, eqy normal-mode equivalence.
- ATPG + stuck-at fault simulation (Fault), coverage with denominator and detected/untestable/aborted/excluded split;
  transition faults if the tool supports them ⚠.
- JTAG TAP (+ IDCODE, scan access); boundary scan only if the harness allows.
- Optional MBIST controller (see P2). The DFT method is developed on H2; the taped-out insertion is done on the core the
  harness uses (H2T, P4b), with the H2D results as the method evidence.

### P4b CSR, traps and privilege (variant H2T; owner's decisions 2026-12-11, final review the same day)
- Starts after G9 sign-off; finishes before P5, because the harness (H2C) is built on H2T. Never merged into H2.
- Scope, H2T "complete" = M-mode + U-mode + PMP + CLINT + PLIC with nesting + divide; `-march=rv32im_zicsr`.
  - Exceptions, precise, with mtval set: illegal instruction, ecall (from M and U), ebreak, instruction/load/store
    address misaligned, instruction/load/store access fault (PMP and bus).
  - Privilege: M and U (mstatus MPP, MPRV; mret; wfi, TW). No S-mode (moved to P9, see below).
  - CSRs: mstatus (MIE/MPIE/MPP/MPRV/TW), misa, mhartid, mvendorid/marchid/mimpid (read-only), mtvec (direct mode),
    mepc, mcause, mtval, mscratch, mie/mip, mcounteren, mcycle/mcycleh, minstret/minstreth, user-readable
    cycle/instret(h) as allowed by mcounteren.
  - Divide: full RV32M (div, divu, rem, remu; spec results for divide-by-zero and overflow), multi-cycle unit.
  - PMP: pmpcfg0-3 / pmpaddr0-15 (16 entries; OFF/TOR/NA4/NAPOT, L lock), checks on fetch/load/store and MPRV.
  - CLINT: mtime/mtimecmp (machine timer interrupt) and msip (software interrupt), MMIO.
  - PLIC: priorities, threshold, claim/complete, a defined set of SoC sources (DMA/stream done, errors, GPIO/UART
    when present); nested interrupts by software in M-mode, shown by tests.
  - The datasheet lists what is absent: S-mode, delegation, Sv32 MMU, CLIC, hypervisor, F/D/C.
- **Stage 0, before any H2T RTL: the H2T architecture spec** (`v2/spec/h2t_arch.md`): CSR list with reset values and
  access rules, trap causes and their priorities, interrupt priorities, MMIO map for CLINT/PLIC and any new peripheral,
  PMP granularity, misa/mvendorid/marchid/mimpid values, wfi/TW behaviour, boot/reset vector. Reported with a
  "【影響 ecosystem】" line (◎); the ecosystem starts its FaultSim/SDK models from it. Every later spec change is reported
  again.
- Stages, each verified before the next: **H2T-1** M-mode, exceptions, CLINT; **H2T-2** divide, U-mode, PMP;
  **H2T-3** PLIC and nesting.
- RTL in a new core directory under `v2/rtl/` (the H2 core and the k4_75 FPGA build stay as they are); its own ADR.
  Each commit that touches `v2/rtl/` is reported (◎) under the standing rule.
- Acceptance: riscv-formal trap/CSR checks (plus the existing 42 instruction checks and the DIV/REM family,
  non-vacuity, mutants); riscv-arch-test rv32i + M + privileged M/U + PMP suites; Spike differential
  (`--isa=rv32im_zicsr --priv=mu`, ecosystem build, read-only, sha256 in the receipt), with the Python ISS as a second
  reference where it models the case; the 1.0 and 2.0 regressions (SoC/board testbenches, fw_v1, G2-G7 suites) re-run
  on H2T; directed tests for PMP lock/priority/MPRV, CLINT, PLIC claim/complete and nested handlers.
- **PYNQ-Z2 FPGA build of H2T**, part of the same new manifest: check utilisation and 75 MHz timing first; if it does
  not fit or close, lower the clock and state it in the manifest.
- Contract: **one new target manifest for the whole of H2T** (RTL + FPGA build + spec), frozen after H2T-3, not one per
  stage; reported with "【影響 ecosystem】" (★); the ecosystem then adds the target. fv2-pynq-k4_75 and its evidence stay
  unchanged.
- Area: divide, PMP, CLINT and PLIC add logic; the Caravel fit (P5) is re-checked after H2T synthesis.
- Physical: H2T goes through the same synthesis/P&R/signoff flow as H2 (same method), before P5.

### P5 full chip (variant H2C)
- Built on H2T (P4b) with the DFT insertion of P4. Preferred: Caravel `user_project_wrapper` (2920 x 3520 um): the H2 die
  2644 x 3607 is the size reference and must be re-floorplanned; 96 debug bits
  to the logic analyzer; GPIO/UART pin map; harness supplies pads, ESD, seal ring, power domains, POR, clocking.
- Alternative study only: own sky130_ef_io pad ring (1.0 Pad_ESD review numbers as the starting point).
- Full-chip: Magic + KLayout DRC, Netgen LVS incl. SRAM SPICE, antenna, density, off-grid, XOR, ERC/latch-up/tap,
  mpw_precheck run.
- **Stream data path on silicon**: the H2 ASIC top leaves the 2.0 stream port unconnected (P1 lint finding, evidence/runs/p1_lint_20261211T090342Z_5502da2/TRIAGE.md); H2C must bring stream in/out to Wishbone or pins.
- **Silicon boot path** (the FPGA's AXI word loader does not exist on silicon): load IMEM/DMEM from the Caravel management
  core over Wishbone (primary) and/or a UART/SPI-flash loader; boot-mode pins; documented sequence; simulated end to end.
- Harness CDC: the Wishbone/management clock vs the user clock is a real crossing: synchronisers or a single-clock
  configuration, with a CDC review (and formal/sim checks of the handshake).
- Full-chip simulation with the Caravel RTL and management firmware (cocotb tests of the template), RTL and gate level.
- Harness interface timing with the Caravel STA scripts; user power domains (vccd1/vccd2) and logic-analyzer
  enable/isolation behaviour at power-up.
- Integration hygiene: cell/module name prefixing against Caravel clashes, GDS layer map, LEF/DEF/GDS consistency.
- Design freeze: frozen tag, ECO procedure after freeze, re-sign rules.

### P6 power and reliability
- SAIF from GLS -> per-workload dynamic/leakage power, logic/SRAM split; standby. DONE for H2 so2 / C08 (E45, 2026-12-17:
  42.2 mW active, 40.6 mW waiting, IR/EM rerun); repeat on H2T and for more workloads.
- Static IR/EM (have); dynamic IR, SSN, crosstalk, thermal, aging: ⚠ research-grade estimates at most, stated so.
- Peak power (worst-case activity window from GLS), power-up sequencing analysis, decoupling capacitance plan (decap
  cells already placed + board-level), test-mode (scan shift) power.
- Physical DFM: redundant-via insertion/count where the tools allow, fill-aware parasitic extraction (RCX after fill)
  and re-run STA on it.

### P7 package and evaluation board
- Package/pin map from the harness choice; bond diagram, package parasitics estimate.
- KiCad schematic + layout of a bring-up board (power/sequencing, oscillator, UART, JTAG, test points, current sense);
  ERC/DRC, Gerber/BOM. Fabrication = user's money and decision.

### P8 release
- SDK/BSP/HAL: reuse the ecosystem FaultSDK (no second SDK); a silicon target there is P8 work on the ecosystem side.
- Datasheet (every number tagged by evidence class) and limitations. Per core: H2 "illegal opcodes halt the core; no CSR
  file, no traps"; H2T (the taped-out core): RV32IM + Zicsr, M and U modes, PMP 16 entries, CLINT (timer + software
  interrupt) + PLIC, precise exceptions with mtval, software-nested interrupts; not supported: S-mode, delegation,
  Sv32 MMU, CLIC, hypervisor, F/D/C.
- First-silicon bring-up plan, shmoo template, FPGA rehearsal of the bring-up flow through the ecosystem board runner
  (`packages/fault-sdk/v2_board_run.py`; board time from the user), release tree + SHA256, limits list.
- Board sessions (bring-up rehearsal and any other board run): each needs the owner's approval, a new SSH key, and the
  owner installing the runner on the board; nothing runs on the board without all three.
- Executable bring-up scripts, not only a plan: power-on/short-open checks, boot test, scan test, CPU/AI instruction tests,
  frequency and voltage sweep driver (shmoo), current measurement, silicon acceptance criteria, failure-diagnosis tree.

## 3b. Policy (owner, 2026-12-11): everything that can be done here without paying

- Every item above is done locally with free tools. Paid steps (PCB fabrication, parts, shuttle submission) are not
  done; their files are prepared to the point of ordering and stop there.
- Owner, same day: "能做就做" (if it can be done, do it). So the roadmap's optional items are scheduled too, as P9 below.
- H2T scope fixed by the owner's review (2026-12-11): M + U + PMP + CLINT + PLIC/nesting + divide. S-mode, delegation,
  sret, Sv32 MMU and CLIC are P9 options (no software user without an MMU; FaultOS needs M/U only).

### P9 optional extensions (after P8's first complete release; each a separate variant with its own gate)
- S-mode with medeleg/mideleg delegation and sret, together with an Sv32 MMU (TLB + page-table walker); CLIC hardware
  preemption. New contract (★).
- RISC-V external debug module (JTAG DTM + DM, halt/resume/abstract register access, GDB/OpenOCD session in simulation and
  on the FPGA). Changes the contract: new manifest and a "【影響 ecosystem】" report before it enters any FPGA build.
- Clock gating (ICG cells on idle units) with clock-gating STA checks and the power saving measured against ungated.
- LBIST (LFSR/MISR) and scan test compression, coverage compared with plain scan.
- FreeRTOS port on H2T (timer interrupt + trap), run in simulation and on the FPGA.
- Pipelined core as a separate study core, compared on the G10 workloads; never replaces H2/H2T in this release.
- **State 2026-12-24:** all seven are done in simulation, synthesis or formal checks (ADR-0041, `p9/README.md`). Not done: FreeRTOS and a GDB session on the FPGA, which need a board session with the owner's approval.
- Rule for all P9 items: none goes into the taped-out core (H2C) unless it passes the same verification as H2T and
  the owner approves; a P9 item that fails is kept as a documented negative result.

## 4. Interfaces with fault-v-ecosystem (agreed 2026-12-11)

- `fv2-pynq-k4_75` (ADR-0029, pinned at f7272017) is an FPGA target. H2D/H2C variants that keep functional mode unchanged
  do not affect it. H2T changes the ISA/contract: architecture spec reported before RTL (◎), one new manifest incl. its PYNQ-Z2 build
  frozen after H2T-3 (★); the old target is untouched.
- March C- firmware lives in the ecosystem (P2); this track cites its receipt. The FPGA RTL and that contract are not changed under this track without telling the ecosystem first.
- At G9 signoff: hand the ecosystem the H2 identity (commit, GDS and netlist sha256, report path); it closes the
  ecosystem release-check "h2" blocker.
- When the H2C pin map is fixed: tell the ecosystem.
- The ecosystem repo is never edited from here; its tools (Spike, FaultSDK, board runner) are used read-only.

### 4b. Joint dependency map (agreed with the ecosystem session, 2026-12-12)

Hardware deliverables (impact: — none, ◎ report with 【影響 ecosystem】, ★ new manifest):

| # | Hardware deliverable | When | Impact | Must include |
|---|---|---|---|---|
| H0 | fv2-pynq-k4_75 at f7272017 | frozen | — (a v2/rtl bug fix: ◎, maybe ★ re-pin, asked first) | |
| H1 | H2T arch spec (`v2/spec/h2t_arch.md`) | v0.2.2 now | ◎ each change | |
| H2 | G9 sign-off of the H2 ASIC | days of machine time | ◎ | commit, GDS + netlist sha256, report path; **any later change of that identity (GLS/SDF, multi-corner, precheck fixes) is ◎ again** |
| H3 | G10 board run on PYNQ-Z2 (owner session) | when the owner runs it | **◎** | receipt path and target (upgrades LAB04/INT05 to board level) |
| H4 | H2T RTL (H2T-1..3), after G9 sign-off | weeks | ◎ each v2/rtl commit | **RTL retirement trace** (RVFI-like, h2t_arch §9) so the ecosystem model is the reference |
| H5 | H2T contract frozen after H2T-3 | after H4 | ★ new manifest | **PYNQ bitstream sha256 + PL identity word** (root runner allow-lists by hash); explicit `-march`/`-mabi` string (`rv32im_zicsr`, ilp32) |
| H6 | H2C full chip: pin map + bring-up interface | after H5 | ◎ | pins (UART/GPIO/clock/reset/LA) **and a boot-protocol description** (how a program reaches the chip) |
| H7 | P6-P8 power/package/board/datasheet | later | — (board connector with H6) | |
| H8 | P9 optional variants | last | ★/◎ | |

Ecosystem parts and what they wait for:

| Part | Reads | Can do now | Waits for |
|---|---|---|---|
| FaultSDK | manifest, abi_v1, contracts, fw2 | H0 done; trap-aware crt0 + interrupt HAL on H1 + model | H5 (H2T manifest), H6 (silicon BSP) |
| FaultCC | fv2c.py, numeric_contract | H0 done | H5 (`-march` rv32im, any custom-0 change) |
| FaultSim | H0, H1 | H2 and H2T models exist; Spike differential passed (ecosystem 7340e92) | H4 (RTL trace lockstep), H5 (re-pin model) |
| FaultOS | abi_v1, fv2_seq (+0x410/0x8C0) | H0 HAL done; trap/timer/PLIC/U-mode prototypes on the model | H5 freeze, H8 FreeRTOS |
| FaultNN | numeric_contract, theorem_R | done | nothing unless the numeric contract changes (◎, pinned file) |
| FaultDebug | halt_cause, fault_pc/fault_addr | H0 done; mcause/mtval decode on H1 | H5, H8 (debug module) |
| FaultLab | G6/G7/G10 evidence, G9 identity | consumes G10 now (LAB04, LAB11, INT05); G10 raw run committed byte-exact | H2 (LAB12, REL "h2" blocker), H3 (board verdicts) |
| FaultStudio | manifests, receipts | H0 done | H5 (new target card) |

## 5. Order

P0 -> P1 + P2 (parallel; P2 needs ngspice) -> P3 -> P4 -> P4b (H2T, after G9 sign-off) -> P5 (on H2T) -> P6 -> P7 -> P8 -> P9 (optional variants), feeding G11 (independent audit) and
G12 (release). The roadmap's §15 items (foundry signoff, OPC/mask, wafer, probing, ATE, silicon characterisation,
ESD/HTOL qualification, yield) stay out of reach and are listed as such in the final report.

## 6. Ecosystem impact table (reviewed by the ecosystem owner, 2026-12-11)

Legend: — no impact, nothing to report; ◎ report with "【影響 ecosystem】", fv2-pynq-k4_75 unaffected; ★ new contract /
new target manifest.

| Item | Impact |
|---|---|
| G9 sign-off of H2 | ◎ commit, GDS/netlist sha256, report path (closes the ecosystem "h2" blocker) |
| G10 report; P1 lint/eqy/GLS/X-prop/reset/deadlock; arch-test and Spike/ISS differential; coverage; port conflicts | — (a G10 board run: ◎, §4b H3) |
| An RTL bug found by P1 that needs a `v2/rtl/` fix | ◎ always; changes FPGA behaviour, may need a re-pin (★) |
| P2 SRAM characterisation and liberty | — |
| P2 March C- | ecosystem-owned; this track cites its receipt |
| P2/P4 hardware MBIST, P4 DFT H2D (ASIC only, wraps the RTL, functional mode unchanged) | — ; ◎ if put into an FPGA build |
| P3 STA matrix, test-mode STA, corner repair | — |
| P4b H2T architecture spec (before H2T-1 RTL) and any later spec change | ◎ |
| P4b H2T RTL commits under `v2/rtl/` | ◎ each commit |
| P4b H2T contract (RTL + PYNQ-Z2 build + spec), frozen after H2T-3 | ★ one new manifest |
| P5 Caravel harness, re-floorplan/route, full-chip DRC/LVS, precheck, CDC, full-chip sim, interface timing, power domains, naming, freeze | — |
| P5 silicon boot path and boot pins; pin map (GPIO/UART/clock/reset/LA) | ◎ when fixed |
| P6 power, peak, sequencing, decap, test-mode power, IR/EM, redundant vias, post-fill PEX | — |
| P7 package, bond diagram, KiCad board (to ordering point) | — ; board connector/pin map reported with the H2C pin map |
| P8 datasheet, limits, release tree | — |
| P8 SDK/BSP/HAL | ecosystem work (FaultSDK silicon target) from the P5 pin map and boot interface |
| P8 bring-up scripts and board rehearsal | — (uses the ecosystem runner read-only); each board session needs owner approval, a new key and the owner installing the runner |
| P9 S-mode + delegation + Sv32 MMU, CLIC, external debug module | ★ |
| P9 FreeRTOS port | ◎ (depends on the H2T contract; FaultSDK inclusion is the ecosystem's call) |
| P9 clock gating, LBIST, compression (ASIC) | — ; ◎ if put into an FPGA build |
| P9 pipelined study core | — ; ★ if put into an FPGA build |

