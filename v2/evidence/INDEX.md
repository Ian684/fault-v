# Evidence index (G0)

Evidence classes: SIM, THEORETICAL, SYNTH, ROUTED(OOC). Nothing here is BOARD_MEASURED or ASIC.

| Evidence ID | Class | Artifact | SHA256 |
|---|---|---|---|
| EV-G0-BASELINE | manifest | `evidence/baseline/fault_v1_baseline_manifest.json` | `0f62403cada4e94843ca14fd847ad1f026676db049081d8bfe4d55e9fd82e49f` |
| EV-G0-BASELINE | stdout | `evidence/baseline/w26_check_package_20261203.txt` | `5cd17545269426e0dd9dda843a61c3096f3995aa32081cf6b375d4ecf71442a7` |
| EV-G0-DOCTOR | stdout | `evidence/doctor/doctor_20261203.json` | `ffb019078252c4466cd4c7a544c342f503ee9e60ae433704d7f719fdd486069e` |
| EV-G0-PILOT | SIM | `evidence/runs/g0_pilot_20261203T074141Z_33948b0c/result.json` | `54ccefca3be56e5dcb5a08e327d97a58da3d6572324c42c2f6d836235105ebe9` |
| EV-G0-PILOT | SIM | `evidence/runs/g0_pilot_20261203T074141Z_33948b0c/meta.json` | `31ddbf5ff9f31f4fb5a3624773abb502b2c4f03ffaae0541ae2772e880fa627a` |
| EV-G0-PILOT | SIM | `evidence/runs/g0_pilot_20261203T074141Z_33948b0c/windows.csv` | `7bc3086fdec32c540bb29b90fddb409f6c4b6de3f4006eedb08b75d6f62df3dd` |
| EV-G0-PILOT | SIM | `evidence/runs/g0_pilot_20261203T074141Z_33948b0c/edge_windows.csv` | `4f98157b7c3dee908a0d31d9fc6f7a4364620c5a257ff60b00a8f42782c05eb8` |
| EV-G0-MODEL | artifact | `models/cwru_pilot/model_int8.json` | `c52125d100a066091bed44d0b126e9e281ec3b8214beea509260db036c2b649c` |
| EV-G0-RTL-SIM | SIM | `verify/bounds/vectors.txt` | `f738ad2e7f330942210450aeffdba49156a7b8d0f9918e73c04c01bb90a29006` |
| EV-G0-RTL-SIM | SIM | `verify/bounds/mutants_result.txt` | `a9a13b911ca0ca853a5b4df1f323a8bb49384efc9685ee4f847a8b183384a8a6` |
| EV-G0-EXHAUSTIVE | THEORETICAL+SIM | `verify/bounds/exhaustive_reduced_result.json` | `18eb8e1926194a51489e48b3b254dc323ba82eb3a259d2e03698e2dd8c153dd7` |
| EV-G0-OOC | SYNTH/ROUTED-OOC | `fpga/g0_ooc/util_routed_ooc.rpt` | `f4d0abd42211e637ae653f650db87b0ce63ae4cbe74f6acbe30dff5229340ab5` |
| EV-G0-OOC | SYNTH/ROUTED-OOC | `fpga/g0_ooc/timing_routed_ooc.rpt` | `8853bee8265176061882234e6b662644383d50f06ca78fa12cb98ff59fe8bd64` |
| EV-G0-OOC | log | `fpga/g0_ooc/vivado.log` | `0d44622fac6a6b5ceeaa2cff7c9837f93692c3274e6a5b8dbc0a6d27e378feb8` |
| EV-G0-LIT | doc | `docs/research/novelty_matrix.csv` | `07129af3e64db0266e5b7d97a5c75c3d0d9b821d38619f2eca12b1128bbd53fa` |
| EV-G0-DATA | data | `data/cwru/SHA256SUMS` | `fc6b4421f592c94fb4252692b3d934ce7bac07e8d4fb2457ef432306b546731e` |

Earlier pilot runs are kept and superseded, not deleted: g0_pilot_20261203T073841Z_e4221ab9 (frame-major only, hop 512 smoke), g0_pilot_20261203T074047Z_fedc7430 (hidden-major smoke, hop 512).
Data files live outside the repo in data/cwru (not redistributed); see SHA256SUMS.

## Second batch (direction (a))
| Evidence ID | Class | Artifact |
|---|---|---|
| EV-G0-HARDER | SIM+op-count | `evidence/runs/g0_harder_20261203T080801Z_5285416a` (CWRU fault9, hop 128) |
| EV-G0-HARDER | SIM+op-count | `evidence/runs/g0_harder_20261203T084025Z_efebe69b` (CWRU fault9 flat, hop 64) |
| EV-G0-HARDER | SIM+op-count | `evidence/runs/g0_harder_20261203T082536Z_2457358b` (Speech kws10, hop 256) |
| EV-G0-HARDER | SIM+op-count | `evidence/runs/g0_harder_20261203T084135Z_ec604b7f` (Speech kws10 flat, hop 128) |
| superseded | — | `evidence/runs/g0_harder_20261203T080605Z_b5169242` (script edited mid-run; SUPERSEDED.md) |
| EV-G0-DATA | data | Speech Commands v0.02 tar.gz SHA256 `af14739ee7dc311471de98f5f9d2c9191b18aedfe957f4a6ff791c709868ff58` (2,428,923,189 B, CC BY 4.0); CWRU now 36 files in `data/cwru/SHA256SUMS` |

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
73c082432bbc984a3a72c39b94dfd896be16166cb724c7c8b0bbd40dfa552bea  verify/feed/engine.log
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
| EV-G1-TEST | SIM | `evidence/g1/test_once/` (speech), `evidence/g1/test_once_pu/` (Paderborn); freeze manifests `models/manifests/freeze_g1*.json` |

## G2 batch 1
| Evidence ID | Class | Artifact |
|---|---|---|
| EV-G2-PERF | SIM | `verify/perf/perf_result.txt` (unit test + mutants) |
| EV-G2-PROF | SIM (1.0 RTL) | `verify/fw_v1/profile_fv2_fw_b1_MODE_STREAM.json`, `profile_regions_b1_stream.json`, `fpga/fw_v1/build/gap/prof_*.log` |
| EV-G2-FEED | SIM + ROUTED-OOC | `verify/feed/engine_tb_m1.log`, `engine_tb_m2.log`, `mutants_result.txt`; `fpga/alt1_ooc/util_engine_dual*.rpt` |
| EV-G2-FORMAL | FORMAL_BOUNDED (depth 30) | `verify/formal/bmc_dual0.log`, `bmc_dual1.log`, `bmc_mut_e5.log` (negative control FAILED as required) |
