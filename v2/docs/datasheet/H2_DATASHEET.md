# Fault-V H2 ASIC · preliminary datasheet

**Pre-silicon. No silicon has been fabricated. Nothing here is silicon-measured.**

H2 is the sky130A core layout `p860x590k5r`, sign-off run **so2**. G9 passed with documented shortfalls. Only TT received sign-off. The ASIC wrapper has no external sensor stream. Read [LIMITS.md](LIMITS.md) before selecting a clock or planning bring-up.

H2T — next variant, see v2/rtl/h2t/README.md.

### Reading the evidence

Each class and source applies to the whole paragraph or table it introduces unless a row names its own. Paths start at the repository root. Run IDs expand to `v2/evidence/runs/<id>/`. EV keys refer to `v2/evidence/INDEX.md`. Identifiers, dates and digests identify records. **THEORETICAL** denotes design definitions read from RTL, **SIM** simulation, **SYNTH** synthesized hardware, **ROUTED** layout analysis, **ASIC_ESTIMATED** model estimates and **BOARD_MEASURED** FPGA observations.

| Key | Committed source and receipt |
|---|---|
| Layout | `v2/G09_REPORT.md`, `v2/evidence/g9/so2/meta.json` · EV-G9-SO2, `g9_k5r_so2` |
| Corners | `v2/evidence/g9/so2/pvt/pvt.log` and `v2/evidence/g9/so2/pvt/pvt_45.log` · EV-P3-H2 |
| Fill | `v2/asic/h2/signoff/fillmargin/RESULTS.md` · `p6_fillmargin_so2_20261217T115259Z_0c2a91` |
| Slow sweep | Same fill report · `p6_fillmargin_ss47_20261218T025157Z_3d7ca1` |
| Activity | `v2/G09_REPORT.md` §2b and `v2/asic/h2/signoff/power/gls/RESULTS.md` · EV-G9-E45-SAIF, `e45_gls_20261217T051211Z_d26f35` |
| Benchmark | `v2/G10_REPORT.md`, `v2/evidence/g10/summary.json` · EV-G10-FROZEN, `g10_frozen_20261210T085408Z_e2cd0de` |
| Board | `v2/G10_REPORT.md` §5.5 · EV-G10-BOARD, `v2/evidence/g10/board/20261212T102658Z/` |

## Architecture

**THEORETICAL** · `v2/asic/h2/E41_IDENTITY.md`, `v2/rtl/soc/fv2_soc.sv`, `v2/rtl/v1_zmmul_p/fault_v_asic_top.sv`.

```text
uart_rx -> loader -> IMEM -> CPU -> request arbiter -> MMIO -> GPIO, uart_tx
              |               |           |             |
           run/reset       halt/debug     |       DMA, legacy accelerator
                                          |
                                   DMEM + scratchpad
                                          |
                                streaming sequencer
                                ring checks -> dot engine

             SoC stream I/O terminates inside the ASIC wrapper
```

**THEORETICAL** · `v2/docs/presilicon/PRESILICON_PLAN.md` §1 and `v2/rtl/v1_zmmul_p/` files `decoder.sv`, `control_fsm.sv`, `custom_exec.sv`. The multicycle core implements RV32I with Zmmul (MUL, MULH, MULHSU, MULHU). Illegal opcodes halt the core. There is no CSR file, interrupt handling or trap entry. DIV/REM and FENCE.I are illegal. ECALL, EBREAK, access faults and misalignment also halt execution. Reset to restart.

**THEORETICAL** · `v2/docs/presilicon/PRESILICON_PLAN.md` §1 and `v2/rtl/v1_zmmul_p/custom_exec.sv`. The 12 custom-0 operations cover dot products (DOT4, DOT4SU, DOT8, DOT2SAT), multiply and accumulate (MUL16, MAC16, DOT4ACC), saturation (ADDSAT, ADD8SAT, SUB8SAT) and quantisation (QNT8, RQNT8).

**THEORETICAL** · `v2/rtl/soc/fv2_soc.sv`, `v2/rtl/state/fv2_seq.sv`, `v2/docs/research/ADR/ADR-0019-g4-cpu-pipeline-and-dataflow.md`, `v2/spec/theorem_R.md`. The sequencer reuses valid convolution frames in rings and invalidates history on EPOCH. The DOT4 engine fuses bias, requantisation, ReLU and INT8 packing for convolution and dense jobs. The wrapper retains defaults `SEQ_P=1`, `SEQ_CERT=0`, `CPU_REQ_REG=0` and `CPU_REQ_DEC=0`. GAP frame sums require CPU processing.

## Logical ports and UART boot

**THEORETICAL** · `v2/rtl/v1_zmmul_p/fault_v_asic_top.sv`, `v2/asic/h2/CDC_RDC.md` and `v2/rtl/v1_zmmul_p/` files `fault_v_io.sv`, `fault_v_pkg.sv`, `control_fsm.sv`. These are RTL ports. Package pinout and pad electrical limits are **not characterised**.

| Port | Direction | Function |
|---|---|---|
| `clk` | In | Rising-edge system clock, shared by loader, core and SRAM |
| `reset_n` | In | Active low, asynchronous assertion and synchronous release through 3 flops |
| `uart_rx` | In | Boot receiver, 2-flop synchronizer |
| `gpio_in[1:0]` | In | Synchronized inputs readable at `0x20000204` |
| `uart_tx` | Out | Firmware transmitter, data at `0x20000100`, status at `0x20000104` |
| `running` | Out | Loader released core reset. Can stay high after a CPU halt |
| `boot_error` | Out | Loader error flag, cleared on reset or acceptance of the first sync byte |
| `gpio_out[3:0]` | Out | Software output register at `0x20000200` |
| `debug_status[31:0]` | Out | MSB first, `{19'b0, halt_cause, 6'b0, halted, program_status[1:0]}` |
| `fault_pc[31:0]` | Out | PC latched on halt |
| `fault_addr[31:0]` | Out | Event address latched on halt, interpreted by cause |

**THEORETICAL** · `v2/rtl/v1_zmmul_p/fault_v_asic_top.sv`, `v2/rtl/v1_zmmul_p/fault_v_uart_rx.sv`, `v2/rtl/v1_zmmul_p/fault_v_loader.sv`.

After releasing reset, send idle-high UART at **217 system clocks per bit**. Use a low start bit, 8 data bits least significant first, no parity and a high stop bit. Match the sender to the actual system clock.

| Field in wire order | Encoding |
|---|---|
| Sync | Hex bytes `46 56 01 00` |
| Length | Little-endian 16-bit word count, nonzero and at most 4096 |
| Payload | Little-endian 32-bit words written sequentially from IMEM address zero |
| CRC | Payload bytes only, reflected polynomial `0xEDB88320`, initial `0xFFFFFFFF`, complement the final register and send low byte first |

A valid CRC starts execution after zero-filling through word index 4095. A full image starts immediately. Monitor `running` and `boot_error`. The loader sends no UART acknowledgement. A bad sync sequence returns to sync search. Invalid length, rejected payload write, framing error, CRC failure or an inter-byte timeout of 25000000 clocks during reception flags an error. Resend the whole frame. Payload writes precede CRC acceptance. Reset before reloading a running core. The protocol loads IMEM only.

## Clock selection

**ROUTED** · Layout §2, Corners, Fill and Slow sweep. Standard-cell conditions vary while SRAM uses TT throughout. Slacks are worst setup and hold in ns. The raw SPEF excludes metal fill.

| Cell corner | RC | Period | Capacitance | Setup | Hold | Basis |
|---|---|---:|---|---:|---:|---|
| TT 25 °C 1.80 V | nominal | 40 ns | raw | +8.689 | +0.146 | Layout |
| TT | min | 40 ns | raw | +9.113 | +0.157 | Layout |
| TT | max | 40 ns | raw | +8.399 | +0.137 | Layout |
| FF −40 °C 1.95 V | min | 40 ns | raw | +12.8229 | +0.0139 | Corners |
| FF | nominal | 40 ns | raw | +12.4874 | +0.0081 | Corners |
| FF | max | 40 ns | raw | +12.2510 | +0.0018 | Corners |
| SS 100 °C 1.60 V | max | 40 ns | raw | −1.9986 | +0.5469 | Corners, setup fails |
| SS | nominal | 45 ns | raw | +0.9876 | +0.5629 | Corners |
| SS | min | 45 ns | raw | +1.7784 | +0.5814 | Corners |
| SS | max | 45 ns | raw | +0.5014 | +0.5469 | Corners, no fill margin |
| SS | max | 48 ns | ×1.2 | +0.370 | +0.457 | Slow sweep, modelled fill margin |

**ROUTED** · Fill and Slow sweep. Use TT and FF at 40 ns (25 MHz) for analysis, SS at 48 ns (20.8 MHz) with the modelled allowance. SS slew and capacitance violations remain. FF **min RC** hold tolerates about +9.4% capacitance by interpolation, with −0.001 ns at ×1.1. This tolerance cannot be applied to FF max RC. Slowing the clock cannot fix hold. The next layout requires at least 50 ps resizer hold margin. Actual post-fill timing is **not characterised**.

### Back-annotated gate simulation

**SIM** · `v2/asic/h2/signoff/sdf/RESULTS.md`, repeated 2026-12-23 with wire delays, which xsim had ignored before. The assisted speech test checks internal words. SRAM uses model delays. See [simulation limits](LIMITS.md#simulation-and-verification).

| Corner and period | Result | Run ID |
|---|---|---|
| TT nominal 40 ns | 24/24 words, 0 timing violations | `p1_sdf_gls_tt_nom_40ns_20261222T190223Z_a6afb5` |
| FF min 40 ns | 24/24 words, 0 timing violations | `p1_sdf_gls_ff_min_40ns_20261222T190132Z_bb43d8` |
| SS max 45 ns | 24/24 words, 0 timing violations | `p1_sdf_gls_ss_max_45ns_20261222T185823Z_8c430a` |
| SS max 40 ns | Expected failure (setup slack −2.00 ns): no output word, no violation reported | `p1_sdf_gls_ss_max_40ns_20261222T185943Z_1d7e2c` |
| SS max 48 ns | **not characterised** | Slow sweep covers STA only |

## Power and supply integrity

**ROUTED** · Activity, following the E45 classification in `v2/docs/research/ADR/ADR-0033-g9-verdict.md`. OpenROAD power with functional gate activity, C08 speech, TT 25 MHz nominal RC. The active interval covers one post-startup hop. Idle means waiting for input with clocks running.

| Window | Total | SRAM | Clock | Registers | Combinational |
|---|---:|---:|---:|---:|---:|
| Active, 837.5 µs | 42.18 mW | 25.17 mW | 8.17 mW | 7.31 mW | 1.52 mW |
| Idle, 40 µs | 40.59 mW | 25.17 mW | 8.17 mW | 7.24 mW | 0 mW |

**ROUTED** · Activity and Layout §2. Active min/max RC totals were 41.82 / 42.52 mW. Nominal energy was about 35.3 µJ per hop. Static worst IR drop and maximum average EM utilisation were 0.585 mV and 20% of limit in the original checks, then 0.612 mV and 20.2% with active SAIF.

**ASIC_ESTIMATED** · `v2/asic/h2/signoff/power/peak/RESULTS.md` and `v2/asic/h2d/RESULTS.md`. Window averages exclude glitch power. Instantaneous current and dynamic IR drop are **not characterised**.

| Condition | Power | Receipt |
|---|---|---|
| TT nominal, 1,000-cycle windows | 41.54–43.24 mW | `p6_peak_gls_20261217T135841Z_014ef4` |
| 50-cycle windows within the busiest longer window | 42.12–43.78 mW | `p6_peak_gls_20261217T140943Z_c90540` |
| Scan-shift proxy, TT 25 MHz, 50% toggling on H2 | about 101 mW | EV-G9-SO2 · `v2/evidence/g9/so2/power/power.log` |

## Physical implementation

**ROUTED** · Layout §§1–3 and `v2/asic/h2/E41_IDENTITY.md`. Die 2,644 × 3,607 µm, core 8.545 mm². The design contains 122,470 standard cells (0.888 mm²), 194,777 fillers and 3,940 antenna diodes. The 18 `sky130_sram_2kbyte_1rw1r_32x512_8` macros occupy 5.12 mm² and provide 36 KiB.

| SRAM | Base | Banks | Capacity |
|---|---|---:|---:|
| IMEM | `0x00000000` | 8 | 16 KiB |
| DMEM | `0x10000000` | 8 | 16 KiB |
| Scratchpad | `0x10010000` | 2 | 4 KiB |

**ROUTED** · Layout §2, `v2/docs/research/ADR/ADR-0033-g9-verdict.md`. Connectivity passed. KLayout DRC, antenna and LVS each reported 0 errors. The LVS negative control produced 43 errors. Density had 0 failing windows on FOM, POLY, LI and MET1–MET5 with 700 µm windows and 70 µm steps. BEOL fill DRC found 0 items across 155 categories.

**ROUTED** · Layout §3, `v2/evidence/g9/so2/large_artifacts.sha256`.

| Artifact | SHA-256 |
|---|---|
| `final/gds/fault_v_asic_top.gds` | `78b6d0f9feecbf6ccdbee3b3f6b5f78266483e7045bd7c53c0908c1a331f38db` |
| `final/nl/fault_v_asic_top.nl.v` | `da1173e0ee49f369bce04445b8b6a7a19ff5c80cef998ef4dd7ce0bee63d4c0c` |
| `fill/final_fill/filled.gds.gz` | `a0f40f998da7a8d53e6f87967cd2e5c7137beb33818ce06973a13eb7422cb6c6` |

## Design for test

H2D is a separate scan netlist. Its ports and chains are absent from so2. Sources for all rows are `v2/asic/h2d/RESULTS.md` and `v2/CODEX_HANDOFF.md`.

| Class | Scope | Result |
|---|---|---|
| SYNTH | Scan insertion | 8 chains, 7 × 912 plus 1 × 908, totalling 7,292 cells. SRAM excluded |
| SIM | Chain flush | All lengths matched uniquely · `p4_scan_flush_20261217T120134Z_c053a2` |
| SYNTH | Formal comparison of synthesized s1 against H2D with scan disabled | eqy proved 60,181/60,181 equivalence points · `p1_eqy_equiv_h2d_20261217T112517Z_d188d5e` |
| SIM | Partial Quaigh stuck-at fault simulation | 384 random patterns detected 229,937 of 365,366 unique faults (62.93%). Deterministic ATPG stopped on memory exhaustion |

Equivalence from RTL to the routed netlist remains unconfirmed. Final fault coverage and scan shift/capture timing are **not characterised**.

## AI workload performance

**SIM** · Benchmark §§1–3, 5.3. These are SoC benchmark results. The K4 request options differ from the ASIC defaults (`v2/asic/e49/E49_EQUAL_AREA.md`). For `kws10_primary_flat`, hop 256, 30 test speakers, L2 ends at the class word. B6 starts before reading the replay window. B7 and B10 start after copying the current hop. Ratios are paired cycle medians with 95% confidence intervals.

| Comparison | Median [interval] | Interpretation |
|---|---|---|
| B6 full recomputation / B10 hardware reuse | 34.50× [34.40, 34.63] | Includes B6 input reads |
| B7 software reuse / B10 | 1.096× [1.093, 1.101] | Below the 1.20× target |
| B10 / B9 certified reuse | 0.980× [0.980, 0.980] | Certification cost exceeded savings |

**SIM** · Benchmark §§1–3, 5.3. Primary MAC count fell from 1,461,408 to 52,384 (−96.4%). Fed utilisation reached 89.9%. B10 cold start took 25,150 cycles with preloaded memory. Across the suite, 1,356 records passed with exact classes, 330 exceeded capacity and 306 were inapplicable. B6/B10 on speech GAP fell from 19.4× at hop 256 to 4.9× at hop 2048. For Paderborn and CWRU combined, the B2/B10 cycle ratio had a geometric mean of 13.2× across 10 cells. B2 used preloaded data and completion markers. These secondary samples are limited.

**BOARD_MEASURED** · Board. PYNQ-Z2 K4_50 at 50.0 MHz, same primary speech cell. Warm L2 medians were 17,982 cycles (359.6 µs) for B10 and 19,556 cycles for B7. Each of B10, B7 and B6 matched the oracle on 13,312/13,312 hops. B6 timing included host waits. End-to-end ASIC inference through physical pins is **not characterised**.

## Revision history

| Revision | Evidence basis | Scope |
|---|---|---|
| First draft | ROUTED · Layout, so2 signed 2026-12-14 | H2 core reference |
| First draft, operating-point note | ROUTED · Slow sweep, 2026-12-18 | SS fill allowance, unchanged layout |
