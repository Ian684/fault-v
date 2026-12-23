# Evidence index (G0)

Evidence classes include SIM, THEORETICAL, SYNTH, ROUTED(OOC), and BOARD_MEASURED (G8 and G10).

| Evidence ID | Class | Artifact | SHA256 |
|---|---|---|---|
| EV-G0-BASELINE | manifest | `evidence/baseline/fault_v1_baseline_manifest.json` | `0f62403cada4e94843ca14fd847ad1f026676db049081d8bfe4d55e9fd82e49f` |
| EV-G0-BASELINE | stdout | `evidence/baseline/w26_check_package_20261203.txt` | `5cd17545269426e0dd9dda843a61c3096f3995aa32081cf6b375d4ecf71442a7` |
| EV-G0-RULES | capture | `docs/competition_rules_27th.md` (27th edition, captured 2026-12-03; owner decisions recorded inside; added to the index 2026-12-12 after the Codex E50 audit) | `59606bd4028fdf6a5aefc2bc1c713eaa4c7e36ce11143af478829885187ee399` |
| EV-G0-DOCTOR | stdout | `evidence/doctor/doctor_20261203.json` | `ffb019078252c4466cd4c7a544c342f503ee9e60ae433704d7f719fdd486069e` |
| EV-G0-PILOT | SIM | `evidence/runs/g0_pilot_20261203T074141Z_33948b0c/result.json` | `54ccefca3be56e5dcb5a08e327d97a58da3d6572324c42c2f6d836235105ebe9` |
| EV-G0-PILOT | SIM | `evidence/runs/g0_pilot_20261203T074141Z_33948b0c/meta.json` | `31ddbf5ff9f31f4fb5a3624773abb502b2c4f03ffaae0541ae2772e880fa627a` |
| EV-G0-PILOT | SIM | `evidence/runs/g0_pilot_20261203T074141Z_33948b0c/windows.csv` | `7bc3086fdec32c540bb29b90fddb409f6c4b6de3f4006eedb08b75d6f62df3dd` |
| EV-G0-PILOT | SIM | `evidence/runs/g0_pilot_20261203T074141Z_33948b0c/edge_windows.csv` | `4f98157b7c3dee908a0d31d9fc6f7a4364620c5a257ff60b00a8f42782c05eb8` |
| EV-G0-MODEL | artifact | `models/cwru_pilot/model_int8.json` | `c52125d100a066091bed44d0b126e9e281ec3b8214beea509260db036c2b649c` |
| EV-G0-RTL-SIM | SIM | `verify/bounds/vectors.txt` | `f738ad2e7f330942210450aeffdba49156a7b8d0f9918e73c04c01bb90a29006` |
| EV-G0-RTL-SIM | SIM | `verify/bounds/mutants_result.txt` | `a9a13b911ca0ca853a5b4df1f323a8bb49384efc9685ee4f847a8b183384a8a6` |
| EV-G0-EXHAUSTIVE | THEORETICAL+SIM | `verify/bounds/exhaustive_reduced_result.json` | `18eb8e1926194a51489e48b3b254dc323ba82eb3a259d2e03698e2dd8c153dd7` [historic: unverifiable] (no committed version reproduces this digest; rerun in EV-G0-EXHAUSTIVE-R) |
| EV-G0-OOC | SYNTH/ROUTED-OOC | `fpga/g0_ooc/util_routed_ooc.rpt` | `f4d0abd42211e637ae653f650db87b0ce63ae4cbe74f6acbe30dff5229340ab5` |
| EV-G0-OOC | SYNTH/ROUTED-OOC | `fpga/g0_ooc/timing_routed_ooc.rpt` | `8853bee8265176061882234e6b662644383d50f06ca78fa12cb98ff59fe8bd64` |
| EV-G0-OOC | log | `fpga/g0_ooc/vivado.log` | `0d44622fac6a6b5ceeaa2cff7c9837f93692c3274e6a5b8dbc0a6d27e378feb8` |
| EV-G0-LIT | doc | `docs/research/novelty_matrix.csv@c83330d` | `07129af3e64db0266e5b7d97a5c75c3d0d9b821d38619f2eca12b1128bbd53fa` |
| EV-G0-DATA | data | `data/cwru/SHA256SUMS` | `fc6b4421f592c94fb4252692b3d934ce7bac07e8d4fb2457ef432306b546731e` [historic: unverifiable] (the G0 list; extended to 36 files later, see the next EV-G0-DATA row) |

Earlier pilot runs are kept and superseded, not deleted: g0_pilot_20261203T073841Z_e4221ab9 (frame-major only, hop 512 smoke), g0_pilot_20261203T074047Z_fedc7430 (hidden-major smoke, hop 512).
Data files live outside the repo in data/cwru (not redistributed); see SHA256SUMS.

## Second batch (direction (a))
| Evidence ID | Class | Artifact | SHA256 |
|---|---|---|---|
| EV-G0-HARDER | SIM+op-count | `evidence/runs/g0_harder_20261203T080801Z_5285416a` (CWRU fault9, hop 128) |
| EV-G0-HARDER | SIM+op-count | `evidence/runs/g0_harder_20261203T084025Z_efebe69b` (CWRU fault9 flat, hop 64) |
| EV-G0-HARDER | SIM+op-count | `evidence/runs/g0_harder_20261203T082536Z_2457358b` (Speech kws10, hop 256) |
| EV-G0-HARDER | SIM+op-count | `evidence/runs/g0_harder_20261203T084135Z_ec604b7f` (Speech kws10 flat, hop 128) |
| superseded | — | `evidence/runs/g0_harder_20261203T080605Z_b5169242` (script edited mid-run; SUPERSEDED.md) |
| EV-G0-DATA | data (outside git) | `data/speech_commands/speech_commands_v0.02.tar.gz` (2,428,923,189 B, CC BY 4.0) | `af14739ee7dc311471de98f5f9d2c9191b18aedfe957f4a6ff791c709868ff58` |

## Alt-1 G0
| Evidence ID | Class | Artifact |
|---|---|---|
| EV-A1-FEED-V1 | SIM | `verify/baseline_feed/feed_d1.log`, `feed_d2.log` (tb_feed_baseline.sv, run_feed.ps1) |
| EV-A1-FEED-V1 | historical | `history/19_asic_synthesis_sta/logs/stream_mode0.csv` (1.0 regression, DOT ACC/CPU rows) |
| EV-A1-ENGINE | SIM | `verify/feed/engine.log`, `verify/feed/mutants_result.txt` |
| EV-A1-OOC | ROUTED-OOC | `fpga/alt1_ooc/util_*.rpt`, `timing_*.rpt`, `vivado.log` |
| EV-A1-COST | THEORETICAL | `evidence/alt1/cost_model_fault9_*_hop*.json` (scripts/alt1_cost_model.py, 729 points each) |
4fe392b837b8cff71e539854354d9f8f4e330dce7f2c54432bb334f270095c33  verify/baseline_feed/feed_d1.log
78553fdf9748bc01314b739d2c1e0b760e094f4ac3355722560b9b20655397c4  verify/baseline_feed/feed_d2.log
73c082432bbc984a3a72c39b94dfd896be16166cb724c7c8b0bbd40dfa552bea  verify/feed/engine.log@0e0a341
5849a0cc8ddb090eeff8be635c836dcd56074db748fb8f8dad65edac8d71cfd3  verify/feed/mutants_result.txt
a3c8913b1f7a6a61708178c11b9e816a17298e4bcc4ec85993dc064d90e1bd1d  fpga/alt1_ooc/util_fv2_dot_engine.rpt
420a6e772384546fe508665c65f83e36123e49121787eafa9e805f7a7a6fad1a  fpga/alt1_ooc/util_fault_v_accelerator.rpt

## G1 first batch
| Evidence ID | Class | Artifact |
|---|---|---|
| EV-G1-EXPORT | SIM | `evidence/g1/export_check.log` (12/12 PASS, negative control) |
| EV-G1-NATIVE | SIM | `evidence/g1/native_all.log` (12/12 bit-exact); `native_all_before_xring_fix.log` (kept FAIL) |
| EV-G1-DATA | data | `models/manifests/cwru_fault9.json`, `speech_kws10.json` |
| EV-G1-REPRO | SIM (1.0 RTL) | `evidence/g1/baseline_repro/` (logs + stream_mode0/1.csv identical to history) |
| EV-G1-FW | SIM (1.0 RTL) | `evidence/g1/fw_v1/{gap,flat}/` (result_*.json, xsim logs, artifacts.sha256) |
| EV-G1-MODELS | artifact | `models/cwru_pilot/fault9_v1/`, `models/speech_pilot/kws10_v1/` (re-exported, ADR-0009) |
005d2fb4e18a8252f25c02322844a47db0a805d761d73360c3d5be057071d9bc  evidence/g1/export_check.log
305e3bb8d6eda5fff95e5bfeaa2b5a34f1b9612ecaedd26e59569696ec7a3d0e  evidence/g1/native_all.log
6fef479371cd16ef95c0a1b93e335aee168f1a0d1c6a9add2e0edd7f3d6ba4b8  evidence/g1/baseline_repro/stream_mode0.csv
7a516c8767d204d3c2f9eda979433e821ce6fffc288f47fb78d74297e2642bd1  evidence/g1/fw_v1/gap/result_fv2_fw_b1_MODE_STREAM.json
2a7280ff7d664d0004b2cadc323ef61ab60225245eaa782cc2fd3b645201f556  evidence/g1/fw_v1/flat/result_fv2_fw_b1_MODE_STREAM.json

| Evidence ID | Class | Artifact | SHA256 |
|---|---|---|---|
| EV-G1-TEST | SIM | `evidence/g1/test_once/` (speech), `evidence/g1/test_once_pu/` (Paderborn); freeze manifests `models/manifests/freeze_g1*.json` |

## G2 batch 1
| Evidence ID | Class | Artifact |
|---|---|---|
| EV-G2-PERF | SIM | `verify/perf/perf_result.txt` (unit test + mutants) |
| EV-G2-PROF | SIM (1.0 RTL) | `verify/fw_v1/profile_fv2_fw_b1_MODE_STREAM.json`, `profile_regions_b1_stream.json`, `fpga/fw_v1/build/gap/prof_*.log` |
| EV-G2-FEED | SIM + ROUTED-OOC | `verify/feed/engine_tb_m1.log`, `engine_tb_m2.log`, `mutants_result.txt`; `fpga/alt1_ooc/util_engine_dual*.rpt` |
| EV-G2-FORMAL | FORMAL_BOUNDED (depth 30) | `verify/formal/bmc_dual0.log`, `bmc_dual1.log`, `bmc_mut_e5.log` (negative control FAILED as required) |

## G2 batch 2 / G3 (2026-12-04)
| Evidence ID | Class | Artifact |
|---|---|---|
| EV-G2-FORMAL (ext) | FORMAL_BOUNDED (depth 40, AW=6, G,M<=3) | `verify/formal/g2_formal_result.txt`, `sby_*.log`, `*.sby`, `fv2_dot_engine_formal.sv`; mutants `verify/feed/mutants/f6..f8`; z3 OOM logs `bmc_ext_dual*_d12.log` kept (ADR-0017) |
| EV-G3-ISA | SIM vs independent ISS | `evidence/g3/isa/*.json` (random differential, negative controls, `directed_zmmul.json`) |
| EV-G3-REGRESS | SIM (Zmmul RTL) | `evidence/g3/regress_zmmul/` (1.0 suite on Zmmul core; SHA256SUMS; stream CSVs identical to 1.0) |
| EV-G3-CPU | SIM + ROUTED-OOC | `evidence/g3/b3/*.json`, `fpga/fw_v1/build/*/rv32im/result_b4_*.json`, `fpga/g3_cpu_ooc/util_*.rpt`, `timing_*.rpt` (ADR-0018) |
ce1e74707ede9a26063e6372998a83f7d6bc59e843ad9ed063589187c10f3a5c *evidence/g3/isa/directed_zmmul.json
0ff1508c62116db87893a2c8e18ae8ee36d2dbd81e040ad27325f6b30c3dda7b *evidence/g3/isa/work_rtl.json
a1d286115982840e9644b77f8a49c05bd9a0b7f5df74eb2ed789436259fc8547 *evidence/g3/isa/work_rtl_mut_mulhsu.json
744b571c09f9d49d7db291f0460efd3504e3e3e4e79315edc9980cfdfe432e50 *evidence/g3/isa/work_rtl_nomul.json
f20fd2b86141c2234ccb6bca8086e367fc0914d057b07fd955aba7c7bcdb4089 *evidence/g3/isa/work_v1_zmmul.json
f5c245408e0b982abeee7a29d110ef1298e19aa63add7fcec5e04b3a278026e9 *evidence/g3/b3/flat_result_fv2_fw_b1_plain_MODE_DENSE.json
e2036f0e6ab00c928a1f55aa36c28e08911ca09a2bd600e965f063397f60c379 *evidence/g3/b3/flat_result_fv2_fw_b1_plain_MODE_STREAM.json
bddd6f2b65a3bd8aa911d4442c13b2fc80bad61377ba721432518266a41ae396 *evidence/g3/b3/gap_result_fv2_fw_b1_plain_MODE_DENSE.json
f7e7481e48761011ab222c6a4037fc5f5ec714a2123d76d2518687c3556b58c1 *evidence/g3/b3/gap_result_fv2_fw_b1_plain_MODE_STREAM.json
aa6b80cb0235ecbe17d98ae88c8da133a1f31ca354424f374cd01967428a8dba *verify/formal/g2_formal_result.txt
20c1bb9c8db7c99d49efb405f92aa9175b65b9f822a2175b296b83c5293cd9ad *fpga/g3_cpu_ooc/util_pico.rpt
0f9904c028756fe27042b5800985e0d88e445c02cfcc12d9760ca182fe5636a8 *fpga/g3_cpu_ooc/util_v1.rpt
44365a20777049499deb91ab2043b77b4357a27634b0a6ae3eea21168c061e15 *fpga/g3_cpu_ooc/util_zmmul.rpt

## G4 (2026-12-04) — hashes in `evidence/g4/SHA256SUMS`
| Evidence ID | Class | Artifact |
|---|---|---|
| EV-G4-CPU | SIM + ROUTED-OOC | `evidence/g4/cpu/` (custom_exec differential, fw results, util/timing of `rtl/v1_zmmul_p`), `evidence/g4/isa/`, `evidence/g4/regress_zmmul_p/` |
| EV-G4-ENGINE2 | SIM + ROUTED-OOC | `evidence/g4/engine2/` (job logs P=1/4 x speech/fault9/extremes, meta, mutants_result.txt, util/timing d0/d1/d2), `evidence/g4/engine2_utilization.json` |
| EV-G4-MODEL | THEORETICAL | `evidence/g4/dataflow_model.json` (`scripts/g4_dataflow_model.py`) |

## G5 (2026-12-04) — hashes in `evidence/g5/SHA256SUMS`
| Evidence ID | Class | Artifact |
|---|---|---|
| EV-G5-THEOREM | THEORETICAL + FORMAL | `spec/theorem_R.md`; Lemma W proof `evidence/g5/formal/ring_chk_result.txt`, `sby_ring_chk_w{6,8}.log`, mutants `sby_mut_*.log` |
| EV-G5-STREAM | SIM | `evidence/g5/stream/` (6 full-stream logs vs full-recompute oracle, meta, pre-fix W=9 failure log, `mutants_seq_result.txt`) |
| EV-G5-FORMAL | FORMAL_BOUNDED (depth 36) | `evidence/g5/formal/result_p{1,4}.txt`, `result_mut.txt` (replays: P9, P6), `sby_e2_*.log` |
| EV-G5-SYNTH | ROUTED-OOC | `evidence/g5/synth/` (fv2_seq P=1/4), re-timed engines in `evidence/g4/engine2/util_d*.rpt` |

## G6 (2026-12-05) — hashes in `evidence/g6/SHA256SUMS`
| Evidence ID | Class | Artifact |
|---|---|---|
| EV-G6-THEOREM | THEORETICAL | `spec/cert_theorem.md`; `evidence/g6/widths.json` (`scripts/g6_widths.py`) |
| EV-G6-CHECKER | SIM | `evidence/g6/cert_campaign.json` (`verify/cert/cert_campaign.py`, checker `reference/cert_checker.py`) |
| EV-G6-CONTRACT | SIM | `evidence/g6/state/` (directed CERT sets, s9 kill logs, `mutants_seq_result.txt`) |
| EV-G6-POLICY | SIM + ROUTED-OOC | `evidence/g6/policy.json` (`scripts/g6_policy.py`); area/timing in ADR-0021 §5 |
| EV-G6-FORMAL | FORMAL_BOUNDED | `evidence/g6/formal/` (`cert_bsmall_result.txt`: pair clean to frame 83, class to 63, depth coverage 79/55; PDR logs, inconclusive; mutants; harness + .sby) |
| EV-G6-EXH | SIM (exhaustive, reduced domain) | `evidence/g6/exh/` (`exh_result.txt`, per-run logs, `brute_count.py`, superseded `exh_result_bad_decode.txt`) |

## G7 (2026-12-05) — hashes in `evidence/g7/SHA256SUMS`
| Evidence ID | Class | Artifact |
|---|---|---|
| EV-G7-COMPILER | SIM | `evidence/g7/test_fv2c_result.txt` (`verify/soc/test_fv2c.py`); ABI in `spec/abi_v1.md` |
| EV-G7-REGRESS | SIM | `evidence/g7/regression_1p0/` (1.0 suite on the final 2.0 SoC; previous run kept as `*.prev.out`) |
| EV-G7-E33 | SIM | `evidence/g7/e33_counts.json`, `evidence/g7/e33_logs/` (`verify/state/e33_campaign.py`) |
| EV-G7-MUTANTS | SIM | `evidence/g7/mutants_g7_result.{json,txt}`, `evidence/g7/soc_runs/` |
| EV-G7-DSE | SIM + ROUTED-OOC | `evidence/g7/dse_registry.json` (pre-registered), `dse_raw.csv`, `dse_pareto.csv`, `dse_rows/`, `synth/` (util/timing per config) |

## G8 (2026-12-05) — hashes in `evidence/g8/SHA256SUMS`
| Evidence ID | Class | Artifact |
|---|---|---|
| EV-G8-BUILD | ROUTED | `evidence/g8/builds/<tag>/` (timing, clocks, check_timing, DRC, methodology, route, util, util_hier reports, `build.json` with bit/hwh sha256, `sources.list` + `sources.sha256`, `vivado.log`), `evidence/g8/builds/sweep_raw.csv` (every build incl. failures, superseded K3a and `_preDEC`); 11 older tags carry `SOURCES_SHA256_INVALID.txt` (see G08_REPORT §6); `evidence/g8/failed_starts/` (Vivado IP-integrator start failures). Bitstreams are outside git (`fpga/g8_board/out/`, bundles) and identified by sha256 |
| EV-G8-SIM | SIM | `evidence/g8/sim/` (board/SoC testbench runs g8b_* default, g8r_* CPU_REQ_REG, g8d_* CPU_REQ_REG+DEC; every hop exact vs oracle) |
| EV-G8-REGRESS | SIM | `evidence/g8/regression/` (1.0 suite on soc2 default, soc2r REG, soc2rd REG+DEC; mutants g11, g12 detected) |
| EV-G8-BUNDLE | (board inputs, not evidence of a board run) | `evidence/g8/bundles/<tag>.json` (manifest: build result, model, images, stream, sha256 of every file); bundles in `../data/derived/board/bundles/` |
| EV-G8-BOARD | BOARD_MEASURED | `evidence/g8/board/<bundle>/` per run (UTC stamp): `receipts_*.jsonl` (raw), `summary_*.json` (PC-side oracle verdict), `manifest_*.json`, `host_*.log`. K4_75: 121152Z FAIL (host MMIO bug, with `mmio_diag_20261205.*`), 122925Z PASS, 131457Z 30-min stress PASS (receipts outside git, see `receipts_20261205T131457Z.EXTERNAL.txt`); K2_50 124429Z PASS; K3_50 125917Z PASS. `demo_v10/`: v1.0 demo live stress 20/20 (log, per-run evidence JSON, key-login patch, source commit). Bundles of the failed run kept as `bundles/*_host1_struct_mmio.json` |

## PARTIAL fixes (2026-12-05/06)
| Evidence ID | Class | Artifact | SHA256 |
|---|---|---|---|
| EV-G0-DOCTOR | stdout | `evidence/doctor/doctor_20261205.json` | `8c7773843ec54e44a077ca75c774ba6bfc841d8184d9dc7d09d46385e300dfe3` |
| EV-G1-GOLDENS | SIM | `evidence/g1/goldens_ovf_tie/goldens_result.json` | `f631d912956a78cd599d0e26cd3841fb7bbb56a22e3e716e0c7887c8b9db81d1` |
| EV-G1-GOLDENS | THEORETICAL | `evidence/g1/goldens_ovf_tie/acc_bound.json` | `536d8a16a4d6a5e795ee79b6744feb4ff63af316a6e6b3aa510c18d40bd8cc6b` |
| EV-G1-GOLDENS | SIM | `evidence/g1/goldens_ovf_tie/` (meta.json, SHA256SUMS, rqnt8_goldens.txt) | see SHA256SUMS |
| EV-G0-BASELINE | manifest | `evidence/baseline/w24_tree_meta.json` (+ summary.json, w24_wsl_symlinks.tsv); full list `data/manifests/w24_transfer_tree_20261205.jsonl.gz` | `51f619f7ceb4c9473e1f8cf08efffaaabd8a00d894fff30dc47edb8ee6a8b91b` (full list) |

## E20 RVFI groundwork (2026-12-06)

| ID | Class | Artifacts | SHA256 |
|---|---|---|---|
| EV-G3-RVFI-EQUIV | FORMAL_PROVEN (structural equivalence) | `evidence/g3/rvfi_equiv/` — tap copy of the frozen CPU vs `rtl/v1_zmmul_p/fault_v_cpu.sv` (sha in the next row): 5,094/5,094 `$equiv` cells proven; mutant PC+8: 60 unproven, assert fails. riscv-formal results: EV-G3-RVFI. |
| EV-G3-RVFI-EQUIV | source of the equivalence check | `rtl/v1_zmmul_p/fault_v_cpu.sv` | `1cf6acfbf9d06f79083574ec47efb051ce1d25e4c7135bccea2a1be952726b51` |
| EV-G3-RVFI | FORMAL_BOUNDED (BMC depth 24-32, abc bmc3) | `evidence/g3/rvfi/` — riscv-formal c992aa61: 42 PASS, MUL x4 inconclusive (timeout; see EV-G4-CPU SIM), reach 21/21, mutants `mutants/`, `meta.json`, `SHA256SUMS` |

## E04 full-text pass 2 (2026-12-06)

| ID | Class | Artifacts | SHA256 |
|---|---|---|---|
| EV-G0-LIT2 | LITERATURE (full text) | `docs/research/RELATED_WORK.md` §"E04 full-text pass 2", `docs/research/novelty_matrix.csv` P17–P26. PDFs outside git: `E:\Codex\Fault_V2_Diamond\data\papers\` with SHA256SUMS (rows below). |
| EV-G0-LIT2 | literature PDF (outside git) | `data/papers/wand_cikm2003.pdf` | `8ca7bb3d85f4f142f1e5912b1bedbb61917ceef269a49f21b9cb6de578f8cceb` |
| EV-G0-LIT2 | literature PDF (outside git) | `data/papers/fagin_ta_pods2001.pdf` | `e51706555bbc3592c5aab763e21ef68d7d8d8838a8e8c31fc97a67e58238eb52` |
| EV-G0-LIT2 | literature PDF (outside git) | `data/papers/vocell_jssc2020.pdf` | `affe66b516321274fb44ad83759a7807ac8c37ac56522a5686a40e05e565d439` |
| EV-G0-LIT2 | literature PDF (outside git) | `data/papers/ultratrail_tcad2020.pdf` | `663341c5e5f07b22758f40b86783f7d2baa5358644faf461e5863499cbf51085` |
| EV-G0-LIT2 | literature PDF (outside git) | `data/papers/giraldo_tvlsi2021.pdf` | `09394963609195f882cacd4bd0665926f71eebad390940dc8fb5581f43431e46` |
| EV-G0-LIT2 | literature PDF (outside git) | `data/papers/psb_fpga_2026.pdf` | `81843b449d16b3ace6d33205a2623dc71f2fabb919dd844523b1532121093610` |

## G10 exactness gate (2026-12-10)

| ID | Class | Artifacts |
|---|---|---|
| EV-G10-GATE | SIM | `evidence/runs/g10_gate_20261210T002936Z_22f5dde/` (gitignored, local) gate.json sha256 aa662c0c4db5ab34ce615422a4b1e6ba355c7a302ae8e95f75e6fdbd2e5bbb51: 33 OK (200/200, restart at hop 100), 7 REJECTED_CAPACITY, 8 NOT_APPLICABLE, 0 failed. First run `g10_gate_20261209T191109Z_effd57c` kept (B6/B8 restart bug, ADR-0025 §6). |

## EV-V2-TARGET — 2.0 board target manifest (ADR-0029, APPROVED 2026-12-10)

- `v2/contracts/fv2-pynq-k4_75.target.json` (status APPROVED), hardware commit f7272017 (first issue; issued again on 2026-12-23 at 161d78a and at adf656b with the firmware changes of ADR-0038, see the EV-V2-TARGET rows), K4_75 bit / hwh (sha256 in the contract file, fields `sha256`; files not in git).
- `python v2/scripts/make_target_manifest.py verify` → OK (52 files, bit/HWH, recovery image). Four tamper cases
  (bit hash, a bound spec, the recovery HWH, a dropped source) each FAIL.

## EV-G10-GATE-V1 — B0–B5 exactness gate on the fixed firmware (ADR-0028 §6)

- `evidence/runs/g10_gate_v1_20261210T063103Z_10a8b65`: 60 cells (B0, B1, B3, B4, B5P, B5 × Paderborn flat/GAP at
  hops 32–256 and fault9 flat/GAP at 128). All 60 are OK; each run started from reset and matched the oracle on
  every hop.
- B2: `evidence/runs/g10_tune_b2_20261210T063103Z_10a8b65`, which chose `0,1,1` in all 10 cells, all exact.

## EV-G10-FROZEN — G10 frozen test run (ADR-0024, ADR-0028)

- `evidence/runs/g10_frozen_20261210T085408Z_e2cd0de` (local, gitignored): 1,992 records, OK 1,356 (all exact),
  REJECTED_CAPACITY 330, NOT_APPLICABLE 306, ERROR 0; 8 named reruns (ADR-0028 §8, `rerun_20261212.txt`).
- Tracked copy: `evidence/g10/` (summary.json sha256 3b9d85b73fa36cbfef7233ad913895a52d0e90baf0ff808a28d7aae3afd32605, pairs_table.txt, meta.json, RESUMED.txt,
  rerun list, per-record sha256 in records.sha256, SHA256SUMS). Analysis: `benchmarks/g10/analyze.py` (registered; sha256 in the row below).
- Report: `G10_REPORT.md`.
- Supplementary (2026-12-12): `evidence/g10/pareto/` (depth-12 hierarchical utilization from the G8 K1_50/K4_50 routed
  checkpoints, with checkpoint sha256), `evidence/g10/time_tables.json` (`benchmarks/g10/time_tables.py`),
  `evidence/g10/l4_cold.json` (`benchmarks/g10/l4_cold.py`). Verdict: ADR-0030.

## EV-G11-E51 — clean-checkout regression (E51)
- Run: `v2/evidence/runs/e51_clean_20261212T050315Z_045a9df/` (tool `v2/tools/clean_checkout_check.py`, commit 045a9df). result.json sha256 4bd8d180d1660d6e8c91d69b22950a527f013ad56c146e53759cb80e5b14fd8b.
- PASS: analyze.py / time_tables.py / l4_cold.py regenerate the G10 evidence; B10 and B7 primary speech_test_00 reruns equal the
  frozen records; 360 receipts (INDEX.md + g8/g10 SHA256SUMS) verified, 184 only up to CRLF/LF (core.autocrlf), 7 gitignored
  g8 *.backup.log checked in the working tree. Earlier failed runs kept: e51_clean_20261212T043709Z_d97cae9,
  e51_clean_20261212T044537Z_ca73303, e51_clean_20261212T045433Z_59a17b7. Class: SIM (reruns) + receipts. Self-run.

## EV-G11-E50 — E50 audit (2026-12-12)

| ID | class | file | sha256 |
|---|---|---|---|
| EV-G11-E50 | review | `*v2/docs/reviews/E50/PACKET.md` | `43fde35e723e87e5ac33624e5a1049191140c82090f14bcd0589ae319fca90c7` |
| EV-G11-E50 | review | `*v2/docs/reviews/E50/CODEX_AUDIT.md` | `5d55fc644ee90d62ee13e5068f5ea3bd308567a46e11b6e96580e821fede216e` |
| EV-G11-E50 | review | `*v2/docs/reviews/E50/codex_audit_raw.md` | `f8e9f01bb383c12e60ace9868b1153e01c779bb3f7d3947a6f5faeda5bc13432` |

Owner approval of the audit and of Claude's judgement table: recorded in the session on 2026-12-12 (owner message). Reviewer independence limit: see ACCEPTANCE E50.

## EV-G10-BOARD — G10 primary-cell board run (2026-12-12, BOARD_MEASURED)

`evidence/g10/board/20261212T102658Z/` (meta.json, SHA256SUMS, pair_B7_B10.json; receipts, manifests and verified.json per B10/B7/B6). Tools f09fb96, bundles f90b429. Report: G10_REPORT §5.5.
Independent recompute: fault-v-ecosystem fb966dc, receipt k8-g10-board-audit-20261212T145559Z-e9875c7f (all numbers equal; 15/15 mutants caught).

| Evidence ID | Class | Artifact | SHA256 |
|---|---|---|---|
| EV-G9-SO2 | ROUTED (ASIC sign-off, not silicon; folder evidence/g9/so2: verdict, metrics, STA checks nom/min/max, SDC, fill reports, meta.json; GDS 78b6d0f9, netlist da1173e0 and SPEF stay in the WSL store and are listed in this file) | `evidence/g9/so2/large_artifacts.sha256` | `f91356d30298a63e5714270b05499762bc287c883cfcc6fb160400233273b997` |
| EV-G9-SO2 | ROUTED (ASIC sign-off, not silicon; folder evidence/g9/so2: verdict, metrics, STA checks nom/min/max, SDC, fill reports, meta.json; GDS 78b6d0f9, netlist da1173e0 and SPEF stay in the WSL store and are listed in this file) | `evidence/g9/so2/large_artifacts.sha256` | `f91356d30298a63e5714270b05499762bc287c883cfcc6fb160400233273b997` |
| EV-G9-SO2 | ROUTED (ASIC power/clock sweep, tool estimate) | `evidence/g9/so2/power/power.log` (E45 2026-12-17: split, activity sensitivity, 25/40/50 MHz x nom/min/max) | `0a1d20b15faf21114ba61f986af107f5d5ed47561ec62b4fe421b45fd04da74d` |
| EV-P3-H2 | ROUTED (STA analysis) | `evidence/g9/so2/pvt/` (pvt.log 25 MHz, pvt_45.log 22.2 MHz: std cells tt/ss/ff x RC nom/min/max, SRAM TT; capdbg.log) | pvt.log `1efb43bff8cb8a3df18705258c784f125d91ec5ad71ba31e1e517f6f4322526d`, pvt_45.log `79496ddd72575d6220b81bcdd9ca7bf9ab8945a9c0b2217f87ecddfdfd589483` |
| EV-G9-FP | ROUTED (global route; E44 H1 gap80/85x88/88x92/90x95 and H2 floorplan trials p800x540/p820x555/p840x570/p860x590: metrics, configs, GRT/DPL summaries) | `evidence/g9/floorplan_trials/SHA256SUMS` | `055f1ed9fe1d7f35ac8a7c56e5722c11b24b663703899731ddebc9593fc1846c` |
| EV-G12-RELCHK | audit (E55 release checker on main, 15 issues) | `evidence/runs/e55_audit_20261217_main/audit.txt` | `ed4df439f1c4b3c1dd49faae9379c9a146d3b989a1a6087e6b6d613d3ccba658` |
| EV-G0-DATA | data (outside git; CWRU, 36 files, the list in use since the extension; checked 2026-12-17) | `data/cwru/SHA256SUMS` | `8f2d154e1320d4d71168ac98a32f2efcf38d59d8a5ad38249396e3641f0bde7f` |
| EV-E49-AREA | SYNTH (sky130 hd std-cell area) + SIM cycle ratios | `evidence/e49/equal_area.json` | `e8b621dd7cdccdd8d5d535464b3623f129e561a3973d54366a35f5fe84ccf8a5` |
| EV-G0-EXHAUSTIVE-R | THEORETICAL+SIM (rerun 2026-12-17, replaces the unverifiable G0 digest) | `evidence/runs/e55_exhaustive_rerun_20261217/exhaustive_reduced_result.json` | `59837e008da3003dc21c6ef237ede952c364e72b21ef2a23669cf39b4eaed1b1` |
| EV-G10-FROZEN | registered analysis script | `benchmarks/g10/analyze.py` | `19b01477c2eb9f07da9100211207d2bd4276ab6fff09745be87f4a3ef4be381a` |
| EV-G12-RC1 | release candidate 2.0.0-rc1 (local; archive outside git, sha256 in meta.json of the same run) | `evidence/runs/release_2.0.0-rc1_20261217/manifest.json` | `5e903bb72b044e15f2edc8d7e27cca28fcc9276527de436c1cacc9d6f4a05040` |
| EV-G9-E45-SAIF | ROUTED + SIM activity (so2 GLS of C08, SAIF power, IR/EM rerun) | `evidence/runs/e45_gls_20261217T051211Z_d26f35/power/summary.json` | `b123d92136a1975e363ff6f660dc75c7999f1b449020e4da45244970d258781b` |
| EV-G9-E45-SAIF | active-window SAIF mapped to pins | `evidence/runs/e45_gls_20261217T051211Z_d26f35/active.pins.saif.gz` | `f141894618de8b0cdca208356e2baa7dd19606289fb6497d7474cbb4a8975ba8` |
| EV-G9-SO2 | independent LVS-view check (review t6 #7/#8): views aab2d2bb / 504f6041 vs GDS 78b6d0f9 | `evidence/g9/so2/verify_core_lvs_view.json` | `2281e541fc153a8ae3b3d2892218d2e076be84163d36cf504f4793fe7249b5d0` |
| EV-G12-E51 | clean-checkout run 5 after the l4 extract fix (all six checks PASS) | `evidence/runs/e51_clean_20261217T064759Z_4e3dfd5/result.json` | `ca521d1c141f223b44d091f9ca285db511656b27d7ac734618bfd307abb4f29b` |
| EV-R06-ASIC | ROUTED + SIM (H2 vs H1 same capacity, 25 MHz TT) | `evidence/r06/same_capacity.json` | `2fc9bcebf45317bd5fd710101b96ced403f862b2c436362d1570d3204fd97420` |
| EV-R06-ABL | SIM (summary of G10 frozen pairs; ablation B6/B7/B10/B8/B9) | `evidence/r06/ablation.json` | `84e4a9191f78b830a730b4253cee7b9f417eac09bd407731dd45a0462a17b6f5` |
| EV-P1-ACT-SPLIT | SIM (riscv-arch-test split parts vs Spike) | `evidence/runs/p1_archtest_split_20261217T075608Z_919cb29/results.json` | `8aae4bd34b342663db3a32231f6584e5f97673a58585287a88e5d01ed8adebd2` |
| EV-H2T-BOARD | BOARD_MEASURED (H2T run 1, 12,000 windows, oracle PASS) | `evidence/h2t_board/board/H2T62_speech_test/summary_20261219T102947Z.json` | `503caf7f1f1bdbee3b77410e8ecda036203e08b899455f64da0ac8fb06227689` |
| EV-H2T-BOARD | BOARD_MEASURED (H2T 30-min stress, 1,398,000 windows, oracle PASS; receipts outside git, see EXTERNAL.txt) | `evidence/h2t_board/board/H2T62_speech_test/summary_stress_20260930T104617Z.json` | `9eb81e227272f124f1e1bad3d88e21de34e6d4b2060eee0fbae136755715b175` |
| EV-H2T-BOARD | BOARD_MEASURED (H2T C08, CRC 380d3327 = SIM) | `evidence/h2t_board/board/H2T62_c08/summary_c08_20260930T111741Z.json` | `5536a91466b5033371e5c77127bc13ea43142c57184deb2fa549e40cc898ca56` |
| EV-H2T-BOARD | BOARD_MEASURED (H2T IRQ self-test 0x600D0007, halt 9 = SIM) | `evidence/h2t_board/board/irq/irq_receipt_20260930T111749Z.json` | `07029a0a29d7ee93e66625bf59e68153154282f93cf7fc605516d0dc171532a2` |
| EV-H2T-BOARD | target manifest v2, status APPROVED | `contracts/fv2-pynq-h2t-k4_62.target.json@387f477` | `52f4c7619e138ddf4db4415f26af2db184a07efafc9199c162ff02e278236276` |
| EV-P4-ATPG | SIM + SAT (stuck-at ATPG on the H2D and H2C scan netlists, SRAM boundary open / unknown; not routed) | `evidence/runs/p4_atpg_20261222T135713Z_c192521/results.json` | `16fb840b79e71d5517af16417296d9a96f119bd101a4d9c974b0f6f4909c0217` |
| EV-P4-H2C-SCANOFF | formal, structural identity (H2C scan netlist with scan_enable 0 = synthesized h2c_s4; SYNTH netlists) | `evidence/runs/p4_h2c_scan_off_equiv_20261222T135940Z_522c1a6/equiv.json` | `522e684d17c3edf7426d9976ad254b54639eb08d9d91c6b8d03cef5b7b6161a9` |
| EV-R06-AUDIT | review (independent recomputation of the R06 ablation and controls) | `docs/reviews/R06_AUDIT.md` | `2445b0b75050e1bbc6b601185a7057c6c3d563c485bb31a4e589787bdf4f3705` |
| EV-P1-EQY-H2C-RTL | formal, register correspondence (H2C RTL = synthesized h2c_s4: 12,565 of 12,565 cones PROVED, 11,334 flop pairs; SRAMs are black boxes) | `evidence/runs/p1_eqy_rtl_20261222T065322Z_b23ff1d/counts.json` | `b4cc81fbcfddc473728593225b0b2f58d76eab108342685df81d9f29f077a485` |
| EV-P1-EQY-H2C-RTL | formal, negative control (one inverted flop input: CONTROL_DETECTED) | `evidence/runs/p1_eqy_rtl_bad_20261222T141043Z_e56f8b6/counts.json` | `7a1fa7a6aba0ecda440a350ba7212aca3f5ba8d8ab068b017fd8a9bf0b70a81e` |
| EV-P1-EQY-H2C-RTL | formal, earlier run stopped at 9,501 of 12,565 cones (OPEN, kept; not a proof) | `evidence/runs/p1_eqy_rtl_20261222T045207Z_6dc0a4e/counts.json` | `be510cddfdbecd0b6efc277509dcfae4a63322b2193a04ef9198191211d66cc6` |
| EV-P1-EQY-H2C-ROUTE | formal, register correspondence (synthesized h2c_s4 = routed core r106 of sign-off so3: 12,565 of 12,565 cones PROVED) | `evidence/runs/p1_eqy_route_20261222T122311Z_e7b5f99/counts.json` | `b4cc81fbcfddc473728593225b0b2f58d76eab108342685df81d9f29f077a485` |
| EV-P1-EQY-H2C-ROUTE | formal, negative control on r106 (CONTROL_DETECTED) | `evidence/runs/p1_eqy_route_bad_20261222T122313Z_5e07810/counts.json` | `38282d39ad761cd64915ad1f73c2bbec48f0812b6fe5162b2eec414b573125cf` |
| EV-P1-EQY-H2C-ROUTE | formal, the same proof on an earlier routed core (superseded by r106) | `evidence/runs/p1_eqy_route_20261222T085125Z_c9fa52e/counts.json` | `b4cc81fbcfddc473728593225b0b2f58d76eab108342685df81d9f29f077a485` |
| EV-P6-H2C-GLS | SIM (gate-level speech run on the routed core r106, no delays, 64 words, classes equal the RTL run; activity for the power estimate) | `evidence/runs/p6_h2c_gls_gate_20261222T123247Z_85e947/meta.json` | `73f9bb37f34f5304e1119dd2394fec2305f3813d6ef43a2b0bf34b62dd71129f` |
| EV-P6-H2C-GLS | SIM (the same run on the RTL) | `evidence/runs/p6_h2c_gls_rtl_20261222T085652Z_0a2919/meta.json` | `369ff17584e9a60535398b0edf0695a4a983ae783c3c2194a21a85c4c22335dd` |
| EV-P5-H2C-SO2 | ROUTED, **FAIL** (first complete H2C sign-off, r97: 65 slew violations at TT / RC max, fill density; kept) | `evidence/runs/p5_h2c_signoff_so2_20261222T130605Z_1403683/verdict.json` | `da99562b08969bf0ca898ec6f251bb8ae37efc23e217fdabea7c50e84787a4d4` |
| EV-E56-W24 | manifest (1.0 workspace against its list of 2026-12-05: nothing missing, 14 files of the 1.0 closing work of 2026-12-07 differ) | `evidence/runs/e56_w24_tree_check_20261222T141846Z_2507846/tree_check.json` | `5ab0f2de7cc9273f6a9488ee69bb9f35983f17e069f5ff1e1b1a48318db5c458` |
| EV-P5-WRAP-WS1 | ROUTED, **FAIL** (first sign-off of the Caravel wrapper, w15: 321 KLayout markers on frame pins without a via; repaired in w16; kept) | `evidence/runs/p5_h2c_signoff_ws1_20261222T142402Z_9e317dd/verdict.json` | `13d57a6ff3959bed9f75815d86161459bfe9fd2b0265320a0c5b6a3a98767302` |
| EV-P5-H2C-SO3 | ROUTED, PASS (H2C core sign-off, r106, 25 MHz TT, 59 checks: DRC, antenna, LVS with control, three RC corners, IR, fill density and DRC; GDS ccb32193 stays in the WSL store, large_artifacts.sha256; no silicon) | `evidence/runs/p5_h2c_signoff_so3_20261222T142706Z_782b713/verdict.json` | `20662c58ee3bfb17eb96e900dc87db95a92740ae187d7dda024486c350fc6588` |
| EV-P5-H2C-SO3 | ROUTED (receipt with inputs, results and the SHA-256 of every file) | `evidence/runs/p5_h2c_signoff_so3_20261222T142706Z_782b713/meta.json` | `a97184d07d0c6028488d6370bb08de18761d384ed22f29ce54957f776ed36dc9` |
| EV-P3-H2C-SO3 | ROUTED (STA of so3: std cells tt/ss/ff x RC nom/min/max, SRAM TT) | `evidence/runs/p5_h2c_signoff_so3_20261222T142706Z_782b713/pvt/pvt.log` | `c173bc48d00973e32fcb16a4233512d5ff88b0e93f006cc94832857585095cea` |
| EV-P3-H2C-SO3 | ROUTED (the same nine corners with a 5 % derate) | `evidence/runs/p5_h2c_signoff_so3_20261222T142706Z_782b713/pvt/ocv5.txt` | `c81926c6eb648382b1b4439c6639412c5202faec237ecb7f502d6ff403848e19` |
| EV-P6-H2C-SO3 | ROUTED (power of so3 without activity file and clock sweep, tool estimate) | `evidence/runs/p5_h2c_signoff_so3_20261222T142706Z_782b713/power/power.log` | `caf94b2397b992db068e3b2a851f9a4832c10ccc046d22acbb1c6bca2255933b` |
| EV-P6-H2C-SO3 | ROUTED (electromigration screen with the activity of the gate-level speech run, tool estimate) | `evidence/runs/p5_h2c_signoff_so3_20261222T142706Z_782b713/em_saif/em_screen.json` | `090de778dc8c5db4746c3f2773526a6859c6f48276a3ce591970c05d35a0584e` |
| EV-FW2-WRAP32 | SIM (RTL of the whole SoC across 2^32 samples; FAST_GAP fails, the proposed fix and the other builds pass) | `evidence/runs/fw2_wrap32_20261222T173754Z_a7ebe2/README.md` | `0126dbf2772e98155a21634a71dc0ae80cce1c0641ad0703c50216dd2d386519` |
| EV-FW2-WRAP32 | SIM (record of the same runs) | `evidence/runs/fw2_wrap32_20261222T173754Z_a7ebe2/meta.json` | `b5e83dc6e5fd92dc9181a88864391d81ce794d374def9cb01348feb7cd0d1939` |
| EV-P5-WRAP-WS2 | ROUTED (Caravel wrapper sign-off ws2, FAIL: supply rings not connected; kept) | `evidence/runs/p5_h2c_signoff_ws2_20261222T174035Z_52389c/README.md` | `7436f7be1a67c6b85ce273df2aa186b633aa3ffd8bdea2d9d8dbce52dc51d7cf` |
| EV-P5-WRAP-WS2 | ROUTED (chain verdict of ws2, FAIL) | `evidence/runs/p5_h2c_signoff_ws2_20261222T174035Z_52389c/verdict.json` | `3bf18fa7f8fc80147eced176f21813edbe74e0515b53b6b62c80a80c651380d9` |
| EV-G9-SO2-WP | ROUTED (signed H2 so2 fill through the exact interaction deck, 0 markers in 155 categories) | `evidence/runs/h2_so2_fill_wp_20261222T174036Z_576194/meta.json` | `e950efee470bf0685f083fe83db32e7b4dfea77d927b56ebd25ed01c0b9e26d6` |
| EV-P5-H2C-SO3 | ROUTED (supplement: hashes of the fill chain and rule decks, LVS reports, IR drop of both nets; no result changes) | `evidence/runs/p5_h2c_so3_supplement_20261222T180219Z_ca5464/meta.json` | `5a4fc12a62a2536dcc23b3f06759476cb2da0bec018a72bc6386e24506e1ed68` |
| EV-S11-CNN10 | SIM (the 1.0 CNN on the 1.0 and 2.0 SoC, 1,004 of 1,004 windows equal, 11,304 to 852 cycles) | `evidence/runs/cnn10_20261222T182744Z_9752c4/meta.json` | `d2104444acd7d2c7a272742d606dfcc96a714ba94db486127f561c425927b188` |
| EV-S11-CNN10 | SIM (scope and limits) | `benchmarks/cnn10/README.md` | `fbb0fbcaa098834805823f55dc04a96b0513162be43d5083b8e3bc702aac9647` |
| EV-P5-WRAP-WS3 | ROUTED (sign-off of the Caravel wrapper with H2C, 66 checks) | `evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/verdict.json` | `927f349ae7c73325af3a93bbc36bf00b5b94f9d8383d79c9720f9b7066abea07` |
| EV-P5-WRAP-WS3 | ROUTED (identity, hashes and results of ws3) | `evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/meta.json` | `1e2bf1609d71bd8c5c0a8ae318832ed9b38f92b61b5ac672b2d01e49b6afa589` |
| EV-P5-WRAP-WS3 | formal (core and wrapper RTL = wrapper netlist) | `evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/equiv.json` | `c96ecf2685a82e9c8cd3ebe8bf1e6a1e5c62c79416d4028468a07bf40957f122` |
| EV-P5-WRAP-WS3 | ROUTED (ChipFoundry precheck groups on ws3) | `evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/precheck/precheck.json` | `1f7a4a7a2c7809ce6974c1a9d45e195cc9b04d9cea2ae6ca78d1917fb4e15f9b` |
| EV-P5-WRAP-WS3 | ROUTED (nine corners of ws3 with a 5 % derate, SRAM TT) | `evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/pvt/ocv5.txt` | `5d2b3f3a8c3923347486610061b26f93fbafbfba795bb0438e617f893f22613b` |
| EV-P5-WRAP-WS3 | ROUTED (electromigration screen of ws3, tool estimate) | `evidence/runs/p5_h2c_signoff_ws3_20261222T222343Z_3082211/em/em_screen.json` | `e268457aee0bd41184031fe388bed2be6bcf3a44a2d18fde6f1eb2e476de5157` |
| EV-P1-SDF-H2 | SIM (H2 so2 gate level with SDF delays, wires included, ff_min, 40 ns: 24/24 words, 0 violations) | `evidence/runs/p1_sdf_gls_ff_min_40ns_20261222T190132Z_bb43d8/meta.json` | `8772af5ea65f1c83055beb021b479fe12216e3fa399b452d80283158131c79d6` |
| EV-P1-SDF-H2 | SIM (H2 so2 gate level with SDF delays, wires included, ss_max, 20 ns: control, fails as expected: no output word) | `evidence/runs/p1_sdf_gls_ss_max_20ns_20261222T185703Z_711a5b/meta.json` | `7c5e42d8cc06c325af5019c2b0a8a930300e1fcdaa0d6aa56c4acda2859d1d82` |
| EV-P1-SDF-H2 | SIM (H2 so2 gate level with SDF delays, wires included, ss_max, 40 ns: control, fails as expected: no output word) | `evidence/runs/p1_sdf_gls_ss_max_40ns_20261222T185943Z_1d7e2c/meta.json` | `9f158f040259ce55ba8f236c77d0903b271942048c763f970359f8efda45751a` |
| EV-P1-SDF-H2 | SIM (H2 so2 gate level with SDF delays, wires included, ss_max, 45 ns: 24/24 words, 0 violations) | `evidence/runs/p1_sdf_gls_ss_max_45ns_20261222T185823Z_8c430a/meta.json` | `b851a6b932d08d67e39c9c4f9c26534b67e209f3bbac63f1a5129f1779cf38ed` |
| EV-P1-SDF-H2 | SIM (H2 so2 gate level with SDF delays, wires included, tt_nom, 40 ns: 24/24 words, 0 violations) | `evidence/runs/p1_sdf_gls_tt_nom_40ns_20261222T190223Z_a6afb5/meta.json` | `5199a814a0ad112cdcfb85d3c40d5675980aefb201b6071edf7809db1cd6ae84` |
| EV-P1-SDF-H2C | SIM (gate level with SDF delays, ff_min, 40 ns, 4 speech hops right, 0 timing violations) | `evidence/runs/p1_h2c_sdf_ff_min_20261222T185423Z_840fe5/meta.json` | `f8d23d1fa5e52d59374a90832ba4e6f7d6ca0e59adf60d0ab417f8bd0b042a60` |
| EV-P1-SDF-H2C | SIM (gate level with SDF delays, ss_max, 40 ns, 4 speech hops right, 0 timing violations) | `evidence/runs/p1_h2c_sdf_ss_max_20261222T185304Z_a0b090/meta.json` | `50ee2db75665654fb1f86a99509313f20fec3ff3508f379ef79ff3e4c1ac0aa3` |
| EV-P1-SDF-H2C | SIM (control, ss_max, 20 ns clock: the delay probe shows that xsim ignored the wire delays; earlier runs do not count) | `evidence/runs/p1_h2c_sdf_ss_max_control_20261222T183800Z_e542cc/meta.json` | `a0fe5d2a5db1e233eddd4cf4fbc54d2d7ace7c96ed9506af204bd4f740a179ec` |
| EV-P1-SDF-H2C | SIM (control, ss_max, 10 ns clock, fails as it must: violations reported; clock buffer delays equal to the SDF file) | `evidence/runs/p1_h2c_sdf_ss_max_control_20261222T185853Z_4290af/meta.json` | `ccc6a786e0adce293532c1abda2241b99ac12def62f14e04f2ec62c912088ad9` |
| EV-P1-SDF-H2C | SIM (control, ss_max, 20 ns clock, fails as it must: 0 violations, first hop wrong or missing; clock buffer delays equal to the SDF file) | `evidence/runs/p1_h2c_sdf_ss_max_control_20261222T222334Z_39062c/meta.json` | `81032b0062fd5681c1f200e2a4777164895e26d000e620f68d571f33afba9351` |
| EV-P1-SDF-H2C | SIM (control, ss_max, 30 ns clock, fails as it must: 6 violations, first hop wrong or missing; clock buffer delays equal to the SDF file) | `evidence/runs/p1_h2c_sdf_ss_max_control_20261222T222434Z_6f92b8/meta.json` | `a50d96ac98e3eb98d3b29755764f91d0cd3f044f614f69b0a273c00a9ead2a7c` |
| EV-P1-SDF-H2C | SIM (gate level with SDF delays, tt_nom, 40 ns, 4 speech hops right, 0 timing violations) | `evidence/runs/p1_h2c_sdf_tt_nom_20261222T185543Z_eb4179/meta.json` | `732c3a660053fde166d287aa57435ed13e02c03c75f305eda1440694c408a2dc` |
| EV-G12-RC2 | local release candidate 2.0.0-rc2: checks, archive, verification in a fresh directory (not published) | `evidence/runs/release_2.0.0-rc2_20261222T224142Z/meta.json` | `0cb188cbe8c45e7f509d78b94969759adf72740694b98654c4573456a6c57688` |
| EV-FW2-REGRESS | SIM (firmware fix of ADR-0038: 42 tests on the clean commit 161d78a, all as expected; two known limits named) | `evidence/runs/fw2_regress_20261222T234222Z_d64ca6/README.md` | `d4c75840fd96b3909c8b4fe63f643213e1ed2bb0ff7c5dd2770982142dfb11e2` |
| EV-FW2-REGRESS | SIM (every result and input hash of the same run) | `evidence/runs/fw2_regress_20261222T234222Z_d64ca6/meta.json` | `bb52b8a1024eba0b9aa541d93e763daf28d022ae554f7997a52053a3a77ea30e` |
| EV-FW2-BUILDS | build comparison (222 firmware builds before and after the fix: 179 identical, 42 changed, all FAST_GAP) and SIM trial of a more general fix, not applied | `evidence/runs/fw2_builds_20261222T234808Z_ddccf1/README.md` | `dc5dfc8045910be37cf8dc7a2bde2b7284143bd8423361f0b1b76de0b2a0edc1` |
| EV-FW2-BUILDS | build comparison (one line per build) | `evidence/runs/fw2_builds_20261222T234808Z_ddccf1/builds.tsv` | `825086efd8afc23abce6e68d3b3942620429e11a170e287abdd380d0f2ff6151` |
| EV-FW2-BUILDS | record of the same runs | `evidence/runs/fw2_builds_20261222T234808Z_ddccf1/meta.json` | `0503c03d02cdf4ce6ab2594acf6ca04ab075198b70c43e0d9a172b562ff4e765` |
| EV-H2T-BOARD | target manifest v3, status APPROVED (firmware fix of ADR-0038, 2026-12-23) | `contracts/fv2-pynq-h2t-k4_62.target.json@bbd7d2b` | `8f54a5cb6a34a40770c5e09cad230d21ff850335ed8d8fd1a07c6f9419518636` |
| EV-V2-TARGET | target manifest at 161d78a, status APPROVED (firmware fix of ADR-0038, 2026-12-23) | `contracts/fv2-pynq-k4_75.target.json@bbd7d2b` | `ebbcca3d1df7c465de8b2db6907776016809ca619b3aab54acb457707ebccbd5` |
| EV-P5-H2C-FREEZE | record of files (H2C final, ADR-0039: hashes of 29 archived layout files, 38 source files and the approved pin map) | `evidence/runs/h2c_freeze_20261222T235526Z_437d42/meta.json` | `bb5d10368242eac2ad61e0c7160f6c359e874866b02994a3ad0def7343906b71` |
| EV-P5-PRECHECK-CVC | ROUTED (OEB check PASS and electrical rule check of wrapper ws3, with controls) | `evidence/runs/p5_h2c_precheck_cvc_20261223T001512Z_99eea7/README.md` | `d2fa819c261a49292dbf5a5d3614849bded85eee986748b238fb969b542693c0` |
| EV-P5-PRECHECK-CVC | ROUTED (official precheck group lvs with oeb) | `evidence/runs/p5_h2c_precheck_cvc_20261223T001512Z_99eea7/precheck/precheck.json` | `6ff98e0a90b5559a46017b6415d5dd7ba3ea77826e1af358fee5c1fc81f97127` |
| EV-P5-PRECHECK-CVC | ROUTED (eight cases, five of them controls) | `evidence/runs/p5_h2c_precheck_cvc_20261223T001512Z_99eea7/cases/cases.json` | `7bd70330bed1a85964cc25245ce4436db7524f2241af362ba4e917465488608c` |
| EV-P5-PRECHECK-CVC | record of the run | `evidence/runs/p5_h2c_precheck_cvc_20261223T001512Z_99eea7/meta.json` | `e35f08241027fd7f6ef51375191b1b792f701ea92860fbaecd97c7bd604b446a` |
| EV-P5-MAGIC-DRC | ROUTED (Magic rule check of wrapper ws3: 2 markers beside the abstract of the SRAM, 0 with the SRAM as drawn, controls) | `evidence/runs/p5_h2c_magic_drc_20261223T003305Z_aeb65d/README.md` | `5658770a50dd75d61fd9adad4ac8d5ff475a0a69e858a49aa8846ed12ff63841` |
| EV-P5-MAGIC-DRC | ROUTED (report of the official optional check) | `evidence/runs/p5_h2c_magic_drc_20261223T003305Z_aeb65d/magic/outputs/reports/magic_drc_check.drc.report` | `da3921d53af5369d581d6a5992072466891c4906d3cbc04c618a33db55be5a6c` |
| EV-P5-MAGIC-DRC | ROUTED (same places with the real SRAM layout) | `evidence/runs/p5_h2c_magic_drc_20261223T003305Z_aeb65d/controls/magic_real_sram.tsv` | `d5bfbd0f08aa10da002ebae795dfe6fb96f75caac479b8850c878281139ced5f` |
| EV-P5-MAGIC-DRC | record of the run | `evidence/runs/p5_h2c_magic_drc_20261223T003305Z_aeb65d/meta.json` | `9fef27129370eeb0262030e866558d5fc1810fe2a72a9463a1befa9a13cec508` |
| EV-G12-RC3 | local release candidate 2.0.0-rc3: checks, archive, verification in a fresh directory (not published) | `evidence/runs/release_2.0.0-rc3_20261223T003555Z/meta.json` | `506308c3a0c162c9cb02cbba18e3c2bf4109437918f1ffd5efdb6b6e40ab980f` |
| EV-FW2-REGRESS | SIM (second change of ADR-0038: 49 tests on the clean commit adf656b, all as expected; no known limit of the running time) | `evidence/runs/fw2_regress_20261223T033521Z_246b4a/README.md` | `0361cf568137d81b31785bca19929bea36a645f1cc378b345f2105690054da17` |
| EV-FW2-REGRESS | SIM (every result and input hash of the same run) | `evidence/runs/fw2_regress_20261223T033521Z_246b4a/meta.json` | `016b1c19463b8a45efcc3133bd354a563bcd41e379d7d2e9c10189c09f094d45` |
| EV-FW2-BUILDS | build comparison (222 firmware builds before and after the second change of ADR-0038: none changed, one links neither way) | `evidence/runs/fw2_builds_20261223T033505Z_5c1e0a/README.md` | `04d4724213cd526096451b6d157573d1c17801ebcf3d5a1969a27f7eb87326dc` |
| EV-FW2-BUILDS | build comparison (one line per build) | `evidence/runs/fw2_builds_20261223T033505Z_5c1e0a/builds.tsv` | `2f57fbec35807b2be6f7fb501732488a89b5c91190d159a2392a78bff948da6d` |
| EV-FW2-BUILDS | record of the same comparison | `evidence/runs/fw2_builds_20261223T033505Z_5c1e0a/meta.json` | `e3224ef0ab1043753042d571cd5934896dc915e5c9d72464e38c7f6c03b6f05a` |
| EV-H2T-BOARD | target manifest v4, status APPROVED (second firmware change of ADR-0038, 2026-12-23) | `contracts/fv2-pynq-h2t-k4_62.target.json` | `bb8c0138d66e4258e1354a158d1a86ef3d20ac28c2ec514b935b483ab62acc6c` |
| EV-V2-TARGET | target manifest at adf656b, status APPROVED (second firmware change of ADR-0038, 2026-12-23) | `contracts/fv2-pynq-k4_75.target.json` | `1c6eeb44ced7f8d369ed1cc37cf9e2b7a0d5647f98afe2b85aab127effb29a25` |
| EV-FW2-SHAPES | SIM (284 random model shapes through the firmware source of adf656b over one whole period of its counters, all right; control found) | `evidence/runs/fw2_shapes_20261223T034829Z_7c8753/README.md` | `0035fa83ea32e9447a76bed3f952a173a1c9d959c69038d9aeccc6b5ea670a12` |
| EV-FW2-SHAPES | SIM (every shape with its result) | `evidence/runs/fw2_shapes_20261223T034829Z_7c8753/meta.json` | `ca0922f1d5ae7e34eafa3c01b2033581782d69cf5bc05f11e85af95b078fc04e` |
| EV-G12-RC4 | local release candidate 2.0.0-rc4: checks, archive, verification in a fresh directory (not published) | `evidence/runs/release_2.0.0-rc4_20261223T034952Z/meta.json` | `ba2f900c18669545f91eee7f1fe500ff501bcd17ce50fcb7532efaefcc9acdf0` |
| EV-P5-H2C-IDENTITY | ROUTED (signed-off netlist of so3 = netlist of the wrapper proof, apart from fill cells; two controls) | `evidence/runs/p5_h2c_identity_20261223T051457Z_bb27e8/netlist_same.json` | `125d6899bb36cc5197aff5a9a28ebfb331b118b86896fcf36695b071674a8020` |
| EV-P5-H2C-IDENTITY | ROUTED (SRAM layout as used = released OpenRAM macro without one isolated strip of metal 2) | `evidence/runs/p5_h2c_identity_20261223T051457Z_bb27e8/sram_macro_diff.json` | `e16d0d393cd723e39d10755d71916f87c8d4b61c642c1d595e1ecc117bde28d1` |
| EV-P5-H2C-IDENTITY | record of both comparisons | `evidence/runs/p5_h2c_identity_20261223T051457Z_bb27e8/meta.json` | `3252503e2a563d68f545b251b9ce31326dde659ffb01e7e138fc0d3f1a31fdd9` |
| EV-FW2-BOARD | BOARD_MEASURED (PYNQ-Z2, both targets: 33 of 33 jobs each as expected, one of them past 2^32 samples; rehearsal SIM) | `evidence/runs/fw2_board_20261223T082339Z_8195cc/README.md` | `5d931f1f4e9d0a4b19411b38465a6c826ac90bb7f1c35d9c050bf9af004b6ff7` |
| EV-FW2-BOARD | BOARD_MEASURED (targets, totals, hashes of all files) | `evidence/runs/fw2_board_20261223T082339Z_8195cc/meta.json` | `a83f117fe3fa61ac50d37ee950cadedb07a218814d4da3e046bc40e796c86d4d` |
| EV-LAB04-AUDIT | SIM (audit: three standard cores against B10 on 30 ECG patients, agrees with the ecosystem) | `evidence/runs/lab04_audit_20261223T082531Z_f8c20b/audit.json` | `5cb3879c06354f36fb6e073b7cf38e2e261616763e32464f690feb2412713876` |
| EV-LAB04-AUDIT | SIM (audit: the 1.0 chip's three modes on the same cells, agrees; outside the registration of LAB04) | `evidence/runs/lab04_audit_20261223T082531Z_f8c20b/extension_simulation.json` | `007495ba6684b07a5cd63af9042855121ec9db2a12d2da929bed70673553f36f` |
| EV-LAB04-AUDIT | meta | `evidence/runs/lab04_audit_20261223T082531Z_f8c20b/meta.json` | `b3d01ed1b38dfd7dccd77540f5cf8b9c4558f8af8316b390fdf9c62cf9e158cc` |
| EV-G12-RC5 | local release candidate 2.0.0-rc5: checks, archive, verification in a fresh directory (not published) | `evidence/runs/release_2.0.0-rc5_20261223T082714Z/meta.json` | `4f0a38d3e3f434d6a34557c707bd43e69f491ebcede4281159532a795ab7619e` |
| EV-LAB04-BOARD | BOARD_MEASURED (audit: six baseline cores on the PYNQ-Z2, 720 runs equal to the simulation; outside the registration of LAB04) | `evidence/runs/lab04_board_audit_20261223T085040Z_5a465c/board.json` | `82323fa008f40400541c0ddee5b81973948df02fb6ade8a8ee11bfcdb6dd70e1` |
| EV-LAB04-BOARD | meta | `evidence/runs/lab04_board_audit_20261223T085040Z_5a465c/meta.json` | `18422078755753936ad3cf66b9c87b3f698e6cbefc5ba9529357b9fa2886399b` |
| EV-G12-REL | release 2.0.0: checks, archive, verification in a fresh directory; published as the GitHub release v2.0.0 | `evidence/runs/release_2.0.0_20261223T100337Z/meta.json` | `9647cbf065fad2aa0370f7c2d5d1ab3c53de5aa83ab07a5c86e461816e71f55d` |
| EV-P9-RTOS | SIM (P9: FreeRTOS V11.3.3 unmodified on the unmodified H2T RTL, 1,000 ticks at 1 kHz, 0 register errors, 3 controls caught; three earlier runs with test faults are kept) | `evidence/runs/p9_freertos_20261223T113827Z_c3676a/results.json` | `bb4a8c3207dcd6a5c3b5518f285a32447c068de65e0963124422ce9db9089570` |
| EV-P9-RTOS | meta | `evidence/runs/p9_freertos_20261223T113827Z_c3676a/meta.json` | `f186f22a28c8bd21f6cd516c77a79890c0612aeee51146a42f010164896ee687` |
| EV-P9-CG | SYNTH (P9: clock gating of the H2C core before placement, 337 cells, equality proved, same gate-level results, power 37.10 to 28.63 mW at TT 25 MHz) | `evidence/runs/p9_clockgate_20261223T120628Z_31c290/results.json` | `70ba9f8ff0930555ec87ee502786ae43013a72ddaaf60682b69baa8636f26400` |
| EV-P9-CG | meta | `evidence/runs/p9_clockgate_20261223T120628Z_31c290/meta.json` | `014895d6a2b7c63e79460cfd11a46dd80ee750813b80c329a617fa57b0ebeb93` |
| EV-P9-LBIST | SYNTH and SIM (P9: self test and scan compression around the H2 netlist, before placement: self test 97.50 % after 0.33 s, compressed patterns 24.3 times smaller at 0.0002 points less coverage, 583 injected faults with the predicted signature) | `evidence/runs/p9_lbist_20261223T140431Z_eef401/results.json` | `faa83a628102ce0113eb9caea92221e61adb63bb4caf7916a3a9fd8c7926bfad` |
| EV-P9-LBIST | meta | `evidence/runs/p9_lbist_20261223T140431Z_eef401/meta.json` | `75bdb83a28a5638e60e5f6ad3b345d5215aa4859eb08525af71c5b6244857435` |
| EV-P9-CLIC | SIM and SYNTH (P9: CLIC interrupt controller for H2T: 2,000 random programs equal to the model, off = H2T in every cycle, 17 broken copies found, 66.5 instead of 185.5 cycles to the handler's work, core area +3.8 % before placement) | `evidence/runs/p9_clic_20261223T145803Z_c08d81/results.json` | `90b96b1559dbeb6a3092ae56fc739feba1f85fe9ab3d8b038c731077eaeda4d4` |
| EV-P9-CLIC | meta | `evidence/runs/p9_clic_20261223T145803Z_c08d81/meta.json` | `a104f56326978fdde306f2d250133261302275ee70fd3cbee3941c90fc4285c4` |
| EV-P9-DEBUG | SIM and SYNTH (P9: debug support for H2T: unmodified OpenOCD and GDB over simulated JTAG 72 of 72 checks at three speeds, 59,834 halts without error in every CPU state, no debugger = H2T in every cycle, 31 broken copies found, +10.5 % of the core area before placement) | `evidence/runs/p9_debug_20261223T184945Z_6560a9/results.json` | `e51c8479f7c78d92ae3a3d4e9f38b5bf34dd0abf3e5d83e3cb50755ceb07e383` |
| EV-P9-DEBUG | meta | `evidence/runs/p9_debug_20261223T184945Z_6560a9/meta.json` | `a878d68a0cf660775f3d42a9485f62c47b248232aa89163ba5e8244ccd67b30f` |
| EV-P9-SMODE | SIM and SYNTH (P9: S-mode and Sv32 for H2T: 53 of 53 applicable riscv-arch-test tests equal Spike, 2,000 random programs equal the model, off = H2T in every cycle, 40 broken copies found, core area +11.6 % before placement) | `evidence/runs/p9_smode_20261223T185618Z_b2826d/results.json` | `97a8d759b16753da574c9f5e7f81f7ea59f21fcc98b28d9c5adf419f1ea55d62` |
| EV-P9-SMODE | meta | `evidence/runs/p9_smode_20261223T185618Z_b2826d/meta.json` | `52e4d1a2a49b20ce211aa1857c5f248546194ac5d37ad3f9fc6762b51e11f26f` |
| EV-P9-PIPE | SIM, BMC and SYNTH (P9: pipelined core with the instructions of H2T: 81 of 81 riscv-formal checks bounded to 32 cycles, 3,000 random programs equal the model, 35 broken copies found, 3.0 to 3.7 times fewer cycles for the G10 firmware on the CPU alone, core area +4.7 % before placement) | `evidence/runs/p9_pipeline_20261223T213352Z_ef0724/results.json` | `0762aeb59637b64f004d360d6e376ddf4e047b8131ebaa8014dea180acc54d17` |
| EV-P9-PIPE | meta | `evidence/runs/p9_pipeline_20261223T213352Z_ef0724/meta.json` | `74554beabd5513d14a08dbd0bb005fffb2f3951c66c88ea86eec1d3e9fda428f` |
| EV-P9-FPGA | ROUTED-OOC (P9: H2T and four versions placed and routed out of context for xc7z020 at 16 ns: H2T +0.24, debug +0.26, S-mode -0.15, pipelined -0.96, CLIC -6.27 ns; no bitstream, no board run) | `evidence/runs/p9_fpga_ooc_20261223T191244Z_c63332/results.json` | `44103b5f7ac0f7fc2295923bc7ef06ae15dfde2a32bb1b3a5754c507388097ab` |
| EV-P9-FPGA | meta | `evidence/runs/p9_fpga_ooc_20261223T191244Z_c63332/meta.json` | `5e656cde07462ea756acd381a8dd2041dfa93719035176eaa57c0090c5bbeec7` |
