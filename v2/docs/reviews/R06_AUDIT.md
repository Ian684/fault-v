# R06 audit | Ablation, strong controls and ASIC capacity

2026-12-20 · Reviewed at `2b4041943b8697d7f237f3843160648e331cde00`. Paths relative to `v2/` unless specified.

**Recommend PARTIAL.** The ablation reproduces, the independent review is complete and the controls support exact reuse on the tested workloads. R01/R05 stand. R02/R03/R04 remain NOT_SUPPORTED. The remaining gap is the scope of C3. H2 improves all three *derived* metrics under the stated power assumptions. It also costs 20% more die and 25% more active power. Neither chip's activity trace measures the ten comparison cells. The unqualified chip Pareto and per-cell energy claims exceed this evidence.

For closure, specify the Pareto objectives and restrict the claim to modeled speed, energy and throughput per die area at the stated operating point, explicitly accepting the area and power trade-offs. If retaining a workload-specific energy claim, supply matched H1/B2 and H2/B10 activity over comparable inference boundaries or defensible bounds on their power ratio for each cell. Correct the control and population descriptions below. No change to the acceptance ledger is made here.

## Independent replay

From the repository root, run `../venv/Scripts/python.exe -B v2/docs/reviews/r06_audit/recompute.py`. Append `--units` to print both warm medians and each unit ratio. Python 3.12.10, standard library, read-only. Neither published analysis program was imported or executed. No new simulation, EDA, oracle inference or bootstrap was run. CI endpoints below are checked against the published summaries only.

SHA-256 of original bytes. The first two entries matched `evidence/g10/SHA256SUMS` (all six entries checked). The analysis file matched the index and both summaries. The ablation digest identifies the reviewed copy.

| File | SHA-256 |
|---|---|
| evidence/g10/records.sha256 | `0c2d90c50472092bf90d35a112f794b686d98b7eeea4fe686ffb1e8f781582c5` |
| evidence/g10/summary.json | `3b9d85b73fa36cbfef7233ad913895a52d0e90baf0ff808a28d7aae3afd32605` |
| benchmarks/g10/analyze.py | `19b01477c2eb9f07da9100211207d2bd4276ab6fff09745be87f4a3ef4be381a` |
| evidence/r06/ablation.json | `84e4a9191f78b830a730b4253cee7b9f417eac09bd407731dd45a0462a17b6f5` |
| evidence/r06/same_capacity.json (EV-R06-ASIC) | `2fc9bcebf45317bd5fd710101b96ced403f862b2c436362d1570d3204fd97420` |
| W24 H0_H1_PPA_Report.md | `bf01c7801739c9d20870c78074e56d82a3b5c6059e0cb78b1a11754a4481a89b` |
| E45 power/summary.json | `b123d92136a1975e363ff6f660dc75c7999f1b449020e4da45244970d258781b` |

**SIM.** All 1,992 files in `evidence/runs/g10_frozen_20261210T085408Z_e2cd0de/runs/` matched the manifest before parsing, including `B0_f9_flat_128_f9_test_0.json` (`7c4b5091…`). File sets and record identities agreed. Final statuses were 1,356 OK, 330 REJECTED_CAPACITY and 306 NOT_APPLICABLE. All OK records had exact=true and equal checked, passing and recorded hop counts. No ERROR or MISMATCH remained. ADR-0028 §§7–8 and G10 §1 document reclassifications and eight infrastructure reruns.

Following ADR-0024 §6 and ADR-0028 §3, discard indices 0–2 once per unit, take median L2, divide baseline by candidate for the same model, hop and unit, then take the median of those ratios. Match complete unit sets. Weight each available cell equally in geometric means. Check the missing-unit lists too. Of 178 G10 pair rows, 41 have zero pairs and 137 have medians. **No differences over 0.1%** against either JSON. All 137 medians agree exactly. Counts, limited flags, factor summaries and decomposition also agree. The JSONs publish cell statistics, not individual ratios.

### Findings on R06_ABLATION_CONTROLS.md

Each numerical result below is independently rebuilt unless identified as a source check. Speech and all-cell columns give geometric mean and cell count. Ranges cover all available cells.

| SIM pair and factor | Speech | All | Min–max | Finding |
|---|---:|---:|---:|---|
| B6/B7 firmware reuse | 15.09292 (5) | 9.41595 (15) | 3.13601–31.46502 | CONFIRMED |
| B7/B10 hardware state | 1.15379 (5) | 1.14032 (15) | 0.83619–1.52952 | CONFIRMED |
| B6/B10 combined | 14.11351 (6) | 10.22679 (16) | 3.74636–34.49513 | CONFIRMED |
| B10/B9 certificate with reuse | 0.98460 (2) | 0.94117 (7) | 0.88850–0.98932 | CONFIRMED |
| B7/B9 hardware and certificate | 1.12467 (2) | 1.07912 (7) | 0.74255–1.45057 | CONFIRMED |
| B6/B8 dense certificate | 0.99947 (2) | 0.99589 (7) | 0.99380–0.99958 | CONFIRMED |

| Claim | Finding | Evidence and qualification |
|---|---|---|
| Scope, provenance, verdicts | CONFIRMED | R06 row and EV-R06-ASIC match the stated division of work. Static inspection of `benchmarks/r06/ablation.py` shows one summary input, a digest guard, exactness assertion and the stated output. No R06 rerun required. G10 §§2,6 support the five dispositions. C1–C3 are the author's grouping. ADR-0024 §7 governs over the unfrozen pilot YAML, including B6/B10 for R01 and the equal-resource test for R04. |
| All cycles from xsim, blanket SIM label | WRONG | Frozen `benchmarks/g10/run_v1.py` uses Icarus/vvp for B4. All cycle ratios are SIM. Board, formal, FPGA resources and ASIC projections in the controls need separate labels. |
| “Registered” and “all” | CONFIRMED | Valid local shorthand for non-limited and combined summaries. ADR-0028 §§2–3 also registered pu3 (6 bearings) and f9 (9 recordings), both limited. Only speech flat hop 256 with 30 speakers is primary. Flat speech 1024/2048 exceed capacity. B7 GAP 2048 fails firmware stack reserve (ADR-0025 §6). GAP certificates do not apply. Different cell sets explain why aggregate factors cannot be multiplied. |
| Same engine, model, budget and factor definitions | CONFIRMED | ADR-0024 §2, ADR-0025 §§2–3 and ADR-0026. Same model parameters per cell. B7 uses a different buffer layout, B6 re-sums GAP, B8/B9 enable certificate hardware and fallback. A literal identical memory image would be WRONG. Primary B7 and B10 use 18,416 and 16,976 B of 18,432 B respectively, with identical 15,008 B weights and 328 B biases (raw budgets). |
| C1 and primary arithmetic | CONFIRMED | B6/B7 31.465024 (31.47 or 31.5), B7/B10 1.096143, product 34.490173, direct 34.495127. Largest absolute product residual 0.08709% at pu3 flat 64 across 15 cells. Medians need not multiply exactly. Primary engine MACs 1,461,408 to 52,384 for either reuse path, down 96.4% (ADR-0028 §4a, G10 §2). |
| Reuse share and attribution | CONFIRMED | log(B6/B7) divided by log(B6/B10) gives 80.117–106.084%, primary 97.403%. Above 100% means hardware lost ground. G10 §3 supports reuse as the main contributor. Pure causal attribution to the algorithm alone is UNSUPPORTED because replay I/O, EPOCH, buffer work and GAP handling also change. |
| Hardware range and exceptions | CONFIRMED | 11/15 in 1.10–1.53 before rounding, plus primary 1.096. pu3 flat 32 loses at 0.83619 and 64 is near parity at 1.00407. Also pu3 GAP 32/64 give 1.04917/1.08342. ADR-0024 §6 requires ≥5% and CI excluding one for an improvement. |
| Certificate never wins alone | CONFIRMED | Seven tested flat medians per comparison, all below one. The printed ≤0.989 is rounded (actual maximum 0.989324), and 1.000 rounds up from 0.999578. B7/B9 gains where present coincide with a faster hardware path despite certificate overhead. Primary B10/B9 0.979894, B7/B9 1.074400. G10 §§2–3 support R02 NOT_SUPPORTED. No universal loss or significant difference on every cell follows. |
| Cross-platform ratios and ranks | CONFIRMED | Ten pu3/f9 cells each. B0 546.037, B1 16.835, B2 13.235, B3 53.001, B4 PicoRV32 40.946, B5P CV32E40P 9.200, B5 XPULP 3.515. All 70 medians exceed one. Closest is B5 pu3 GAP 32 at 1.03079 (G10 §3), below the 5% criterion. These are descriptive cycle ratios. |

### Controls, confounders and omissions

| Claim | Finding | Evidence and qualification |
|---|---|---|
| B7 as strong exact streaming control | CONFIRMED | H-J/H-J2 and ADR-0024 §2 designate it. ADR-0025 §3 documents the constant table, sticky check once per hop, amortized compaction and idle-only configuration. Same engine and budget. G10 §2 and summary give 30/30, 1.096× [1.093, 1.101], below 1.20. R03 NOT_SUPPORTED. |
| No per-job address arithmetic | WRONG | Only layers 0 through L−2. Frozen `runtime/fw2/fv2_b7.c` lines 71–84 compute the final convolution destination per job. Equal effort is a stated design aim. Optimality or objectively equal effort is UNSUPPORTED. Mirroring exceeded budget by 104 B (ADR-0025 §3). |
| Stamp favours B7 by about 30 cycles or 0.2% in total | UNSUPPORTED | ADR-0025 §3 estimates this for buffer 0 alone. Frozen firmware lines 61–70 move **all** keep regions (6 + 16 + 0 words per ADR) before FIFO copy and F3. No isolated total cost is supplied. The direction favours B7. |
| B6 exact dense control | CONFIRMED | G10 §2 gives 34.50× [34.40, 34.63], 30/30 exact, R01 SUPPORTED. ADR-0025 §2 explains why the 8,192-sample speech history plus weights cannot fit 18 KiB and why the host resends it. |
| Only possible exact dense implementation | UNSUPPORTED | ADR-0025 motivates this implementation without proving uniqueness or excluding different tilings or schedules. The speech capacity argument does not cover every smaller model. |
| All CPU and ring costs inside post-copy L2 | WRONG | Frozen `fv2_main.c` lines 167–203 stamp B6/B8 before EPOCH and FIFO replay, B10/B9 after the ring copy. B7 excludes the moves above. Only in-boundary work is counted. Supplementary paired warm header intervals (L3, `run_g10.py`) give B6/B10 27.525× and B7/B10 1.025×. These include other work and cannot isolate a keep cost. |
| B5 strongest external control, preloads and clocks | CONFIRMED | Fastest tested external geomean. ADR-0027 §3 documents packed SIMD dot products, B5P plain binary and B0–B5 preloaded DMEM. G10 §§3,5.2 distinguish completion intervals from streaming L2. B4 SYNTH-OOC and B5/B5P ROUTED-OOC omit memory and board timing, optimistic for time comparisons only. |
| External control strength beyond tested code | UNSUPPORTED | ADR-0027 §§3–4 omits hardware loops, post-increment and cv.mac in B5. Units can span different windows. B0 has at most 10 hops, others up to 200 subject to DMEM. Division cost can drift. ADR-0028 §§2,6 supersede early tuning with B2 0,1,1 in all ten cells. No speech comparison. |
| C2 and independent oracle | CONFIRMED | `reference/oracle.py` implements separate Python/NumPy compute. Frozen G10 runners check class and all ordinary/fallback logits. Certified hops check class with placeholder logits, without rebuilding certificates (ADR-0026 amendment). G10 §4 and raw exact flags agree on 1,356/1,356 and zero mismatches. Shared inputs and model remain. |
| Reset and gap coverage | CONFIRMED | Within `spec/theorem_R.md` §§6–7 and ADR-0020, gaps require CPU-issued EPOCH. State tests include reset and reconfiguration. ADR-0025 §6 documents a failed restart and fix. Frozen unit starts and output flags alone cannot prove all internal states or arbitrary gaps. |
| Formal controls | CONFIRMED | ADR-0020 proves bounded-input combinational Lemma W at W=6,8 and bounds engine P1–P9 to depth 36 at P=1,4. ADR-0016 e5 fails. ADR-0017 maps f6/f7/f8 to P8a/P6/P7. No unbounded whole-engine proof. |
| Every planted mutant caught by its target property | WRONG | ADR-0016 reports 3/4 simulation kills with e1 equivalent. Targeted formal failures and board verifier mutations are separate populations. |
| Second oracle and board agreement | CONFIRMED | BOARD_MEASURED, G10 §5.5. All ten `evidence/g10/board/20261212T102658Z/SHA256SUMS` entries matched. Direct receipt class words agreed with SIM for 13,312/13,312 hops each B6/B7/B10. Class timestamp minus F3 matched every B7/B10 L2. B6 includes host waits and supports exactness only. §5.5 supersedes the stale NOT_RUN introduction. |
| Ecosystem receipt and 15/15 kills | CONFIRMED | Read-only sibling `fault-v-ecosystem/evidence/k8-g10-board-audit-20261212T145559Z-e9875c7f/receipt.json` and its hash-matched audit.json (`7bad8efb…`) corroborate 30 speakers, own oracle, 13,312 exact each. Separate `k8-g10-board-audit-mutants-20261212/receipt.json` gives 15 caught, zero surviving for the same checker hash. G10 §5.5 describes NumPy and held-out WAVs. Git objects only describes access to hardware revision 76ef32f. Audio and bundles are separate inputs. |
| Easy dataset and 30-speaker accuracy | WRONG | G10 §§2,4 give **239 speakers, 4,074 clips** for 65.7% INT8 accuracy on ten-class speech. Thirty speakers supply timing. YAML H-R/H-C identify easy data and the 0.007-inch pilot. Speech addresses that concern without proving generality. |
| Warm-up and cold start | CONFIRMED | ADR-0024 §6, E47, G10 §5.3 and `l4_cold.json` give three excluded hops and B10 primary median L4 25,150 cycles excluding image load. This does not remove all partial windows. B6 speech_test_00 reaches 615,330 cycles only at hop index 32. G10 §7 also lacks L1, traffic bytes and measured stack peaks. |
| FPGA weaknesses | CONFIRMED | G10 §§5.1–5.2 report unused K4 accelerator 1,286 LUT (ROUTED) and no FPGA B8/B9 build. SIM only for those timings. No measured savings from removing the accelerator. R04's equal-resource requirement still fails. |

## ASIC same-capacity check

**ROUTED inputs.** CONFIRMED by G09 §§2,2b and E41, ADR-0033 and the available external report at `E:/Codex/Fault_V_W24_Transfer/work/fault-v-asic/ppa/formal_h1/H0_H1_PPA_Report.md`. Final H1 h1c_pg_r1 and H2 so2 use 18 × 2 KiB, SKY130 TT, 25 MHz and the same LibreLane image family 02d50f25. Identical end-to-end sign-off procedures are UNSUPPORTED by matching tools alone. Die areas 7,945,990 and 2,644 × 3,607 = 9,536,908 µm² give H2/H1 1.2002. Standard cells 437,062 and approximately 888,000 µm² give about 2.03× (H1 includes tap/antenna).

**Power inputs.** W24 H1 mixed VCD active/idle 33.834/32.569 mW. H2 C08 speech SAIF 42.176/40.589 mW from `evidence/runs/e45_gls_20261217T051211Z_d26f35/power/summary.json` (active rounded from 42.17625). Active ratio 1.2466. Both reports give about 25.2 mW SRAM. Small variation of the ratio across G10 workloads is UNSUPPORTED by this common component alone.

**SIM cycles and ASIC_ESTIMATED projections.** For each independently paired cycle ratio s, equal clock gives projected speed s. H1/H2 energy = s × 33.834 / 42.176. H2/H1 throughput per die area = s × 7,945,990 / 9,536,908. No idle term. All 30 cell triplets and 27 rounded aggregate fields in `same_capacity.json` reproduce. Entries are geometric mean (min–max).

| H1 baseline | SIM cycles H1/H2 | Estimated energy H1/H2 | Estimated throughput/area H2/H1 |
|---|---:|---:|---:|
| B0 | 546.037 (95.090–1763.379) | 438.036 (76.282–1414.600) | 454.949 (79.228–1469.217) |
| B1 | 16.835 (5.204–43.072) | 13.505 (4.175–34.553) | 14.027 (4.336–35.887) |
| B2 | 13.235 (4.893–33.804) | 10.617 (3.925–27.118) | 11.027 (4.077–28.165) |

**C3 arithmetic CONFIRMED.** B2 wins among H1 baselines in 10/10. The reported 13.2×, 10.6× and 11.0× all follow, and every projected ratio exceeds one. Even the weakest B2 cell breaks even on energy only at H2/H1 power 4.893× under these cycle boundaries. **Unqualified C3 UNSUPPORTED.** The margin is encouraging but remains conditional on power and timing boundaries. These are ten limited pu3/f9 cells, with neither same-workload energy measurements nor silicon results. Equal SRAM does not imply equal die area or equal power.
