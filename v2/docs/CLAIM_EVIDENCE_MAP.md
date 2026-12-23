# Claim–evidence map (E52, 2026-12-12; ASIC and G10b rows updated 2026-12-23)

Every claim that a report, poster or talk may make, with its evidence, class and limits. When a sentence is not in this table, it is not a claim. Status values are taken from `docs/acceptance/ACCEPTANCE.csv`.

Evidence classes are never mixed in one sentence: SIM, THEORETICAL, SYNTH, ROUTED, BOARD_MEASURED, ASIC_ESTIMATED.

## 1. Claims that may be made

| # | Claim (as it may be stated) | Number | Class | Evidence | Status | Must be said with it |
|---|---|---|---|---|---|---|
| C1 | Exact streaming state reuse in hardware cuts the cost of one hop against full recomputation on the same SoC and engine | B6/B10 **34.5×** [34.40, 34.63], MAC −96.4% (kws10 flat, hop 256, 30 speakers) | SIM | G10_REPORT §2, EV-G10-FROZEN | R01, R05 PASS | The ratio falls with hop size (4.9–20.3× on the other speech cells; across all non-primary cells with data 3.75–20.31×, lowest pu3 GAP hop 256). State reuse itself is prior art (SOMA, TCN-CUTIE, StreamiNNC). |
| C2 | Every hop matches an independent full-recompute oracle (all logits + class on non-certified hops; class only on certified B8/B9 hops, which emit placeholder logits) | 1,356/1,356 frozen records, every hop; G8 board: 12,000 distinct windows (short run) and a 30-min stress run of 1,420,000 evaluations of the same 12,000 windows (1,408,000 replays), 0 mismatches; state the G10 SIM and G8 board results in separate sentences | SIM; BOARD_MEASURED | EV-G10-FROZEN; EV-G8-BOARD (E38–E40) | PASS | The board numbers are G8 runs (K4_75), not G10. |
| C3 | Exactness is proven at the contract level, not only tested (Theorem R for the supported graph/index contract; the cert theorem under trusted bounds and finite-width arithmetic); the mechanized checks cover local or reduced instances, not the whole SoC RTL | Theorem R (base, induction, boundary), Lemma W mechanized for W = 6, 8; cert theorem | THEORETICAL | spec/theorem_R.md, spec/cert_theorem.md (E24, E27) | PASS | Formal checks are bounded (E31: reduced instance). |
| C4 | The memory feed raises engine utilization | 14% (A0, microbenchmark) → **89.9%** (B10, primary speech cell): different workloads and engines, so this is not an isolated feed effect; the isolated port-feed effect is M1 vs M2 at equal capacity and clock (E14: 1,030 vs 518 cycles for 512 groups) | SIM | G10_REPORT §5.1, ROOFLINE.md | R04 utilization part | It costs logic: `u_eng` 1,766 LUT vs A0 1,288 (ROUTED). R04 as a whole is NOT_SUPPORTED. |
| C5 | The 2.0 SoC closes timing at 76.9 MHz on the PYNQ-Z2 FPGA and runs on the board | K4: WNS +0.302 ns at 76.923 MHz; 30 min board stress, 0 mismatches | ROUTED; BOARD_MEASURED | G08_REPORT, EV-G8-BUILD, EV-G8-BOARD | E36–E40 PASS | 100 MHz not met (−1.588 ns). |
| C6 | Against mature RISC-V cores on the same workload, B10 is faster in cycles | vs PicoRV32 40.9×, CV32E40P 9.2×, CV32E40P + XPULP 3.5× (geomean of 10 pu3/f9 cells) | SIM | G10_REPORT §3 | E11 PASS | Cycles only. The smallest ratio is 1.03× (CV32E40P + XPULP, pu3 GAP, hop 32). At their own clocks the ratios are 31.5×, 11.3× and 5.9×, but their clocks are core-only OOC (CV32E40P: ROUTED-OOC; derived times = SIM cycles / stated clock). pu3/f9 are `limited` (fewer than 30 units). |
| C7 | Real-time margin | B10 234 µs per 32 ms hop (8 kHz stream, hop 256) at 76.9 MHz (0.73%; corrected 2026-12-12 from 16 ms / 1.5%) | SIM + ROUTED clock | G10_REPORT §5.2 | supplementary | Not board-timed in G10. |
| C8 | Model accuracy (a property of the model, not of the hardware) | kws10 flat INT8 65.7% (CI 62.3–68.8%), F1 0.656 | SIM (PC evaluation) | G10_REPORT §4, evidence/g1/test_once | E48 PASS | The INT8 drop is 3.5 pp, above the 2 pp target (E07 WAIVED). Paderborn 54.5%, with weak cross-bearing generalization. |
| C9 | A certificate checker and an early-exit head exist: the cert theorem proves soundness under its assumptions (THEORETICAL); the checker passed its campaign (SIM) | 430/430 genuine accepted, 5,043/5,043 defined attacks rejected; 99.9% of applicable frozen B8/B9 hops certified (this rate includes certificates issued after FC1 completed) | SIM | E28, E29; G10 | PASS | They make the SoC slower (C11). |
| C18 | The H2 layout and the H2C layout with its Caravel wrapper pass the project's sign-off at 25 MHz, TT, 25 °C, 1.80 V | H2 so2 setup +8.40 / hold +0.137 ns; H2C core so3 +10.66 / +0.196 ns; wrapper ws3 +10.48 / +0.197 ns; DRC (KLayout), antenna, LVS 0 | ROUTED | G09_REPORT, EV-G9-SO2, EV-P5-H2C-SO3, EV-P5-WRAP-WS3 | E41–E45 PASS (H2) | No silicon. SRAM models exist for TT only. The shuttle precheck refuses the OpenRAM macros. Its optional Magic check has 2 markers beside the abstract of an SRAM and none with the SRAM as drawn (EV-P5-MAGIC-DRC). Open-source tools, no foundry review |
| C19 | H2C's RTL, synthesized netlist, routed core and wrapper are logically equal | 12,565 of 12,565 cones twice, 350 of 350 wrapper points, all controls found | formal | EV-P1-EQY-H2C-RTL, EV-P1-EQY-H2C-ROUTE, EV-P5-WRAP-WS3 | supplementary | SRAMs are black boxes; no timing |
| C20 | The reuse gain holds in a third domain (PTB-XL ECG), and every window is exact on the FPGA board | 18.69×; 274,750 distinct windows, 0 mismatches | SIM; BOARD_MEASURED | G10B_REPORT | G10b-R, G10b-X SUPPORTED | The other seven ECG cells give 3.79 to 16.14×. G10b-J is NOT_SUPPORTED (0.84×) |
| C22 | The original 1.0 CNN needs 92.4 to 92.5 % fewer cycles on 2.0 than in its best 1.0 mode, with identical outputs | 11,304 to 852 cycles (demo case 0; 858 in cases 1 to 3); 1,004 of 1,004 windows equal to the 1.0 arithmetic | SIM | EV-S11-CNN10, `benchmarks/cnn10/README.md` | supplementary (spec section 11) | The model was rewritten into the 2.0 layer shape; the engine set-up after reset is not counted (68.8 % fewer with it); no board run |
| C23 | The firmware stays right when its sample counter passes 2^32 | One trained speech model, 4,296,007,680 samples in one stream, 4,195,320 of 4,195,320 hops right, on both board targets; three other shapes over a whole counter period; four controls found | BOARD_MEASURED | EV-FW2-BOARD, ADR-0038 | supplementary (E54) | Inputs are random samples that repeat, sent as fast as the core takes them. The earlier results of G7, G8, G10 and G10b were measured with the firmware before the fix |

## 2. Negative results that must be reported, and claims that must NOT be made

| # | Do not claim | Measured instead | Evidence |
|---|---|---|---|
| C10 | "Hardware/software co-design gives ≥ 1.2× over a strong software baseline" | B7/B10 **1.096×**, CI entirely below 1.20 (R03 NOT_SUPPORTED). Most of the gain is the reuse algorithm (B6→B7 31.5×). | G10_REPORT §2–3 |
| C11 | "Certified early exit makes inference faster" | B9 is 0.98× of B10 (R02 NOT_SUPPORTED); B8/B9 boot about 400k cycles slower | G10_REPORT §3, §5.3 |
| C12 | "Better PPA than the 1.0 accelerator at equal resources" | No equal-resource Pareto gain (R04 NOT_SUPPORTED) | G10_REPORT §5.1 |
| C13 | "Novel: hardware streaming state reuse" | Prior art exists (SOMA, TCN-CUTIE silicon). What remains is checkable state validity (epoch/invalidation) plus per-hop bit-exact evidence. | RELATED_WORK.md, E04 |
| C14 | "Tape-out ready", a silicon result, or a maximum ASIC frequency | No tape-out. The sign-off covers one clock and one corner (C18); clock sweeps are not a rating; a shuttle would refuse the OpenRAM macros | datasheet/LIMITS.md |
| C15 | Measured energy | Only tool estimates (ASIC_ESTIMATED), no instrument | R08_STRETCH_TRACKING.md |
| C16 | Comparisons with numbers from papers on other process nodes | Only the qualitative literature layer (G10_REPORT §5.4) | — |
| C17 | Board-measured speedups beyond the primary speech cell and the ECG cells | The board sessions cover B10, B7 and B6 on those cells only | EV-G10-BOARD, G10B_REPORT |
| C21 | Unlimited uptime of the firmware | The counter bug at 2^32 samples is fixed for every model the compiler accepts (C23). No run lasted longer than 65 minutes, and nobody ran a sensor for days | ADR-0038, EV-FW2-REGRESS, EV-FW2-BOARD |

## 3. Open items behind this map

- E50: audited by an AI tool and approved by the owner (2026-12-12). No third party has reviewed it.
- E52 also asks for an anonymous competition draft. The owner prepares the competition submissions (育秀盃, 金矽獎, 全國創意) with the agent when each is submitted. Every number in a draft must come from §1, with the condition in its last column.
