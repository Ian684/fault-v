# E41 · G9 H1 and H2 identity comparison

> H2 same capacity as H1; tool/PDK/macro/SDC/netlist identities; 25 MHz baseline

**PARTIAL.** The addressable memories and physical SRAM banks match. Both designs meet the 25 MHz TT baseline. H2 adds a sequencer with its own DOT4 datapath, so equal engine inventories cannot be claimed. Independently, the so2 manifest lacks a run-specific PDK revision or file hash. The so2 sign-off PASS covers its own checks (E42).

## Which builds were compared

Paths below use these roots. The comparison uses existing records at repository revision `5bafc07e9e1a767a4fccbb9f9fc763bc56e0aec8` and read-only local references.

- **W** = `E:/Codex/Fault_V_W24_Transfer/work/fault-v-asic`. W/routing/WORK_STATE.json and selected_flow.json select `routed_antenna_drive_finish_20261029_173136`. That earlier route is the starting comparison in W/ppa/experiment_contract.json. Its netlist and nominal-only STA would misidentify the final H1.
- **B** = W/w26/delivery/Fault-V_W26. W/ppa/h1/H1_Definition.md identifies the smaller floorplan and final `cand_gap90x95/runs/h1c_pg_r1`. W/w26/WORK_STATE.json records delivery of both H0 and H1. Use B/H1, consistent with `v2/asic/h1repro/{run_h1_sta.sh,state_sta.json,config_sta3.json}` in the main checkout.
- **S** = `v2/evidence/g9/so2`. ADR-0031 and S/meta.json select `p860x590k5r`, so2, run commit `0f6884dc963a82efb9ff27871ae43e74cd97519d` with dirty paths recorded. S/identity_manifest.json has 45 active file entries. Exclude the superseded floorplan entry. Use H2 from `v2/spec/h2t_arch.md` §§1–2, excluding H2T additions.

## Capacity · design sources and physical inventory

**D** = W/design/rtl, **V** = v2/rtl/v1_zmmul_p, **R** = v2/rtl. The main checkout's `v2/asic/h2/{run_synth.sh,sources.txt}` selects the V ASIC wrapper and R/soc/fv2_soc.sv. In the table **M1** means D/fault_v_soc.sv and D/fault_v_memory.sv. **M2** means R/soc/fv2_soc.sv, V/fault_v_memory.sv and R/soc/fv2_mem.sv. Compare the map in v2/spec/abi_v1.md §1.

| Resource | H1 | H2 | Source and calculation |
|---|---|---|---|
| SRAM type | `sky130_sram_2kbyte_1rw1r_32x512_8` | Same | B/H1/netlist/fault_v_asic_top.nl.v and S/identity_manifest.json macros, M1/M2 bank instantiations. Each bank holds 512 × 32 bits = 2 KiB, one RW and one R port. |
| IMEM at 0x00000000 | 4096 words, 8 banks, 16 KiB | 4096 words, 8 banks, 16 KiB | M1/M2 u_imem default WORDS, banks = WORDS / 512 |
| DMEM at 0x10000000 | 4096 words, 8 banks, 16 KiB | 4096 words, 8 banks, 16 KiB | M1/M2 u_dmem default WORDS |
| Scratchpad at 0x10010000 | 1024 words, 2 banks, 4 KiB | 1024 words, 2 banks, 4 KiB | M1/M2 u_scratch explicit WORDS |
| Total | 18 banks, 36 KiB | 18 banks, 36 KiB | Sum above. Counted H1 final u_soc bank instances by region, also listed in v2/asic/h1flow_ref/config_floorplan.json. H2 split follows RTL, total confirmed by S manifest and G09_REPORT.md §2. |
| Host and legacy jobs | 1 RV32 CPU, 1 DMA, 1 accelerator | Same counts, host adds Zmmul | M1/M2 u_cpu, u_dma, u_acc and 32-bit buses, D/V fault_v_cpu.sv and custom_exec.sv, ADR-0018 |
| CPU custom arithmetic | 4 signed 16-bit multipliers, DOT8 in 2 beats | Same widths and count | D and V custom_exec.sv, mul_a/b[0:3], multipliers loop and EU_DOT8_SECOND |
| Legacy accelerator | 1 DOT4 pipeline, 4 signed byte products, 32-bit result | Same | D and V fault_v_accelerator.sv u_pipe and fault_v_dot_pipeline.sv multipliers and rsp_result |
| Additional descriptor engine | 0 | 1, P=1, 4 INT8 products per dot, INT32 accumulation | M1 instance list vs V/fault_v_asic_top.sv and M2 u_seq (SEQ_P=1, SEQ_CERT=0), R/state/fv2_seq.sv u_eng and R/feed/fv2_dot_engine2.sv |

H2 uses the previously idle read port of data SRAM for the engine (M2). Its 5120 addressable data words are the same 4096 + 1024 words above. MMIO and sequencer state do not enlarge that memory. Engine counts describe hardware presence only. They establish no simultaneous throughput.

## Identities

Values are SHA-256 unless marked as a revision. “Same” means the full digest in the H1 column. **I** = S/identity_manifest.json, **L** = S/large_artifacts.sha256. B/manifest.json records the H1 tool and PDK. B/SHA256SUMS lists the delivered files below. The macro stem is the SRAM type above.

| Field | H1 | H2 | Record or file hashed |
|---|---|---|---|
| ghcr.io/librelane/librelane image | `02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302` | Same | B manifest tool_image and I image |
| sky130A Ciel revision | `8afc8346a57fe1ab7934ba5a6056ea8b43078e71` | NOT_RECORDED | B manifest pdk and W/routing/technology_identity.json vs I pdk_version = null |
| PDK sky130_fd_sc_hd__tt_025C_1v80.lib | `8e78e14442062dba34d414fca6490b2f6b96038d4510d1438ca44fee31487135` | NOT_RECORDED | W/routing/technology_identity.json selected_pdk_files for that revision. I contains no corresponding PDK file digest. |
| Macro .antenna.lef | `ef451670a7501ba7a37d62c187952800240b92f7c4ebaaba0d2d32ba1a800acc` | Same | B/macros and I /work/macros |
| Macro .orphan_trim_dedup.gds | `555bf037e24b33637a6cd23d38b4d5c98c2363ece43cd86f110a442c669eb81d` | Same | B/macros and I /work/macros |
| Macro _TT_1p8V_25C.lib | `8656384775f5e10b44bed97b7193dd3188ce8cd60b7c8e02a5a4ad9e35ed03ba` | Same | B/macros and I /work/macros |
| Implementation constraints.sdc | `b268acd6086a713b0889cb55b9c21eb5c73ed648665e5fc20efaa5e75ab41fdc` | Same | W/ppa/h1/cand_gap90x95/inputs and v2/asic/h1flow_ref vs I /work/ppa/h2/p860x590k5/inputs |
| Reviewed sign-off SDC | `979a8d3f988f18efcc3d17a61201caff54c2af681eb10316aa6fd8c965d06203` | `83ff29ffe05b0e57945ed04e6d227657410f46c8d9fd89e605d9414f650dc814` | B/H1/constraints/constraints_reviewed.sdc and S/sdc/constraints_reviewed.sdc (I and meta.json). ADR-0031 §2 documents endpoint tracing. |
| SYNTH mapped implementation input | `88b35c08aa99b400a6bd72d7d1128b2d63fd8e9a04ae0f441698587c29f036f0` | `d09562c4b185277040be24abb0307d7b4a5edbed89ee8a21de4dd9a8f8d47802` | W/design/mapped_top.v per W/ppa/h1/cand_gap90x95/state_floorplan.json, identical to W/design/runs/tt_delivery_reload/final/nl/fault_v_asic_top.nl.v. I /work/design_h2/mapped_top_s1.v |
| ROUTED final logical netlist | `5c11b7c518a443dcfc83f3b71356c808ff66a67c2fbfc49760cff0723f00b8f0` | `da1173e0ee49f369bce04445b8b6a7a19ff5c80cef998ef4dd7ce0bee63d4c0c` | B/H1/netlist/fault_v_asic_top.nl.v and I/L runs/so2/final/nl/fault_v_asic_top.nl.v |

The H1 sign-off GDS differs from the raw macro .gds in W/routing/input_identity.json. The comparison uses the delivered view selected by h1repro/config_sta3.json. For H2, signoff/identity_manifest.py looks for a versions path in the config. S/em/inputs.txt, S/pvt/pvt.log and signoff/fill/run_native_fill.py reference the H1 Ciel revision, but do not bind all so2 route and STA inputs to it. Recover the resolved so2 PDK path and hash the actual library from that run to close this gap.

## ROUTED · 25 MHz baseline

40 ns = 25 MHz. Worst slack in ns at TT 25 °C, 1.80 V, rounded to three decimals. H1 uses B/H1/reports/H1_PPA_result.json (clock_MHz and timing), B/README.md and h1repro/config_sta3.json. H2 uses I clock_period_ns and S/verdict.json per-corner STA checks, also summarized in G09_REPORT.md §2.

| RC | H1 setup | H1 hold | H2 setup | H2 hold |
|---|---:|---:|---:|---:|
| nom | +12.146 | +0.258 | +8.689 | +0.146 |
| min | +13.817 | +0.247 | +9.113 | +0.157 |
| max | +11.018 | +0.245 | +8.399 | +0.137 |

Both have zero setup and hold violations across these RC corners. This is extracted timing only. G09_REPORT.md §5 reports negative H2 SS setup slack at this period. No multi-PVT or silicon claim follows.

## Proposed ACCEPTANCE.csv fields for E41

Keep the requirement and pass condition verbatim. The command fingerprints the H2 manifest from the repository root in Bash, avoiding checkout CRLF conversion. The comparison itself is a manual review against the paths above. All 20 S/meta.json file digests were checked against Git blobs. The large H2 outputs are compared by recorded hashes only.

```csv
status,evidence_id,command,artifact_hash,limitation
PARTIAL,EV-G9-SO2;ADR-0031;v2/asic/h2/E41_IDENTITY.md,git show HEAD:v2/evidence/g9/so2/identity_manifest.json | sha256sum,sha256:f18c88cb511e0acb8ecaacd063a87d8a30e5e7aef330640216c46d891d9739d1,"ROUTED TT 25 MHz both clean. Equal 36 KiB SRAM. H2 adds a sequencer DOT4 engine. so2 PDK revision and library hash NOT_RECORDED. H1 evidence local."
```

## Addendum 2026-12-17 (Claude): so2 PDK identity recovered

The so2 sign-off run's resolved config (`runs/so2/resolved.json`, sha256 `3ba7a98f0eab1d7759213e89adcb43cc9a7cff0e1f0cc2a2f02bd742bb62300d`)
has `PDK_ROOT = /work/pdk/ciel/sky130/versions/8afc8346a57fe1ab7934ba5a6056ea8b43078e71`, `PDK = sky130A`: the same Ciel revision as H1.
All 32 PDK files it names were hashed into `v2/evidence/g9/so2/pdk_identity.json`; `sky130_fd_sc_hd__tt_025C_1v80.lib` is
`8e78e14442062dba34d414fca6490b2f6b96038d4510d1438ca44fee31487135`, identical to H1. The PDK row above is therefore **Same**.

Remaining open point (owner's decision, not changed here): whether "same capacity" means memory capacity (equal: 18 banks,
36 KiB, same macro) or also the compute inventory (H2 adds the 2.0 descriptor engine, which is the H2 design itself).

**Decision 2026-12-17 (owner):** "same capacity" means memory capacity. E41 is PASS; the extra 2.0 engine is the H2 design difference.
