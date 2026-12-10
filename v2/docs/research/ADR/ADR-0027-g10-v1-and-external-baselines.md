# ADR-0027: G10 baselines B0–B5 on the frozen workload

Status: accepted (2026-12-10, before the stage-2 freeze). Related: ADR-0018 (host CPU), ADR-0024 (G10 registration), G01/G03 reports.

## 1. Problem

ADR-0024 §2 re-runs B0–B4 "on the frozen workload". The 1.0 SoC has no streaming input: the firmware reads a stream preloaded into DMEM (16 KiB main plus 4 KiB scratch), next to the weights and the rings. The frozen workload is speech (primary) and Paderborn, with CWRU fault9 as the pilot domain.

## 2. Capacity check (2026-12-10)

`runtime/fw/gen_fw.py` was run for 4 windows, followed by the 1.0 link (`runtime/fw/link.ld`, 1 KiB stack reserve):

| Model | fv2_fw.c (B0/B3) | fv2_fw_b1.c (B1) |
|---|---|---|
| kws10_primary_flat (hop 256) | DMEM overflow by 11,848 B | overflow by 11,864 B |
| kws10_gap (hop 256) | overflow by 3,912 B | overflow by 3,928 B |
| pu3_flat (hop 32) | fits: data 11,360 B, bss 1,196 B | fits: data 11,376 B |
| pu3_gap (hop 32) | fits: data 3,424 B | fits: data 3,440 B |

One speech window is 8,192 samples (the first output needs 8,960). So even a stream of one window plus the weights does not fit the 1.0 memory for either speech model.

## 3. Decision

1. **Speech on 1.0 (B0–B3) is `REJECTED_CAPACITY`.** The link numbers above are the evidence. The 1.0 SoC is not enlarged or modified for this (spec §7.1: "B0 is history reproduction, not the only opponent"). B4 uses "the same memory sizes" (ADR-0024), so it is rejected for speech on the same grounds. The 2.0 baselines B6–B10 carry the speech comparison.
2. **Paderborn pu3 flat and GAP (registered hops 32, 64, 128 and 256) and CWRU fault9 flat and GAP (hop 128, third domain)** run B0, B1, B2, B3 and B4. For each unit, the stream is preloaded with as many hops as fit; the number of hops is recorded per run. The first 3 outputs are warm-up, as in ADR-0024. For B0/B1/B3, the cost per hop rises slowly because the ring index uses software division (G01 §5). So the report gives both the median over hops and the slope, and notes that a longer stream would cost more.
3. **Exactness.** Under `-DG10_LOGITS`, the firmware stores the class and all K logits per window. Every window must match `reference/oracle.py` exactly, on tune before the freeze. The 1.0 firmware has no EPOCH operation, so its only restart is a reset: each unit run starts from reset, and a mid-stream restart is not tested for B0–B4. This is a recorded deviation from ADR-0024 §4, which applies to the 2.0 configurations.
4. **B2 (1.0 DMA + DOT4, "the original best mode").** Built as a hybrid on `fv2_fw_b1.c`:
   - Each dot product whose operands are contiguous and at least `L` words long becomes a job on the 1.0 DOT4 accelerator (`0x20000400`: src_a, src_b, dst, count, start, then a status poll). A receptive field that wraps in a ring is split into two jobs.
   - Shorter dot products stay on in-core `DOT4ACC`.
   - `L` is chosen per layer (conv1, conv2 and flat FC1; conv0 has 2-word dot products and stays in-core) on the Paderborn tune stream at hop 32, from {never, always, 8, 16, 32 words}. One layer is varied at a time while the others use the accelerator: 11 runs per model. The chosen values are frozen in `registry.json`.
   - This keeps B2 from being "the slowest form of the 1.0 accelerator". If no layer gains, B2 equals B1, and that is reported as such.
5. **Platforms.** All five use one C source, `runtime/fw/fv2_fw_b1.c` (ADR-0018), with `-DG10_LOGITS -DMODE_STREAM`.
   - B0 is rv32i with `-DPLAIN_C`, B1 is rv32i with the custom ISA, and B2 is rv32i with `-DB2_ACCEL`; all three run on the unmodified 1.0 SoC (`final/design/rtl`).
   - B3 is `rv32i_zmmul` with `-DPLAIN_C` on `rtl/v1_zmmul_p`. This is the 2.0 host core, so B3 is "plain C on the same CPU as 2.0". G3 used `v1_zmmul`, before the G4 pipeline change.
   - B4 is rv32im with `-DPLAIN_C` on PicoRV32 (`ef203c2b`), using the same link script, so the same memory sizes apply.
   - The driver is `benchmarks/g10/run_v1.py`.
6. **B5 (CV32E40P with its DSP/SIMD extension).** The human approved the download (2026-12-10). The source is `external/cv32e40p`, release tag `cv32e40p_v1.8.3` (360d2728, Solderpad 0.51), with FPU = 0. The test bench `verify/b5_cv32e40p/tb_cv32e40p.sv` (xsim) uses the 1.0 memory map: OBI instruction and data ports, grant in the request cycle, rvalid one cycle later. There are two rows:
   - **B5P:** the B4 rv32im binary, unchanged, with `COREV_PULP = 0`. This is a core-only comparison with B4.
   - **B5:** the same C, with `DOT4ACC` mapped to the Xpulp SIMD dot product `cv.sdotsp.b` (`.insn r 0x7b, 1, 0x54`; same semantics as the 1.0 DOT4ACC) and `COREV_PULP = 1`.

   Limitation: the toolchain (GCC 13.2) has no Xpulp code generation, so B5 does not use hardware loops, post-increment loads or `cv.mac`. A hand-scheduled Xpulp inner loop would be faster. That would be extra tuning effort, and it is listed as an open item rather than done for one baseline only.
7. **Reporting.** Cross-platform rows (1.0, PicoRV32, 2.0) give cycles and wall time at each core's own Fmax in separate columns, from the G3 OOC numbers and the G9 result for 2.0. They are not part of R01–R05, which compare only 2.0 configurations on the same engine, SRAM and clock.

## 4. Smoke results (tune stream, Paderborn flat, hop 32, 2026-12-10)

| Config | Hops (all that fit in DMEM) | Exact (class + logits) | Median cycles per hop |
|---|---|---|---|
| B1 | 60 | 60/60 | 200,811 |
| B2, every layer on the accelerator | 60 | 60/60 | 149,185 |
| B3 | 60 | 60/60 | 668,888 |
| B4 | 60 | 60/60 | 476,693 |
| B0 | 60 | not checked: TIMEOUT at 2·10^8 cycles | about 8.47·10^6 |
| B0, 10 hops | 10 | 10/10 | 8,483,578 |
| B5P (CV32E40P, the B4 binary) | 60 | 60/60 | 111,194 |
| B5 (CV32E40P + `cv.sdotsp.b`) | 60 | 60/60 | 41,071 |

B0 needs about 8.5·10^6 cycles per hop, so it runs with at most 10 hops per unit (`max_hops` = 10) to finish within the 2·10^8-cycle limit. This is a recorded deviation: B0 is a historical reproduction, and its per-hop cost does not depend on the stream length beyond the division slope.

## 5. B2 threshold tuning (tune stream, hop 32; 11 runs per model; every run exact)

The table gives the median cycles per hop. Each row sets the per-layer length thresholds `L1, L2, LF`: 0 means never use the accelerator, 1 means always.

| L1, L2, LF | pu3_flat (60 hops) | pu3_gap (200 hops) |
|---|---|---|
| 1,1,1 (always) | **149,185** | **147,840** |
| 0,1,1 | 159,313 | 157,488 |
| 1,0,1 | 159,361 | 158,080 |
| 1,1,0 | 256,809 | 147,840 (GAP FC1 uses MAC16, so LF has no effect) |
| 8 on one layer | 150,993 | 149,952 / 147,840 |
| 16 on one layer | 150,993 – 163,409 | 147,840 – 161,792 |
| 32,32,32 | 174,425 | 172,096 |

Decision: B2 uses `--b2-l=1,1,1` (every eligible dot product goes on the accelerator) for both models. This is frozen with stage 2. Compared with B1 (in-core custom ISA), B2 saves about 26% per hop on flat.

## 6. Synthesis evidence for B4 and B5 (E11, 2026-12-10)

Out-of-context synthesis, place and route on xc7z020clg400-1 with Vivado 2022.2, using the same flow as G3 (`fpga/g3_cpu_ooc/synth_cpus.tcl`). The CV32E40P script is `fpga/g10_cv32e40p_ooc/synth_cv32e40p.tcl`, with reports in the same folder. The CV32E40P top is `cv32e40p_core` with FPU=0, and its clock gate is a pass-through (`cv32e40p_fpga_clock_gate.sv`), because the latch-based simulation gate is not suitable for FPGA clocking. Memories are outside every core. Timing covers register-to-register paths only; the OOC ports have no I/O delays.

| Core | Period (ns) | WNS (ns) | Met | LUT | FF | DSP | BRAM |
|---|---|---|---|---|---|---|---|
| PicoRV32 (B4) | 10 | +3.259 | yes | 1,433 | 844 | 4 | 0 |
| CV32E40P, COREV_PULP=0 (B5P) | 10 | −4.317 | no | 4,734 | 2,134 | 5 | 0 |
| CV32E40P, COREV_PULP=0 (B5P) | 15 | −0.239 | no | 4,555 | 2,134 | 5 | 0 |
| CV32E40P, COREV_PULP=0 (B5P) | **16** | +0.075 | **yes** | 4,536 | 2,134 | 5 | 0 |
| CV32E40P, COREV_PULP=1 (B5) | 10 | −9.913 | no | 7,234 | 2,488 | 7 | 0 |
| CV32E40P, COREV_PULP=1 (B5) | 21 | −0.147 | no | 6,895 | 2,488 | 7 | 0 |
| CV32E40P, COREV_PULP=1 (B5) | **22** | +0.114 | **yes** | 6,849 | 2,488 | 7 | 0 |

- The 10 ns pass was run twice and gave identical results. Each failed pass is kept.
- The B5P critical path at 16 ns goes through the multiplier (2 DSP48E1, 11 logic levels). The B5 critical path at 21–22 ns has 33 logic levels and is about 69 % routing delay, in the Xpulp datapath.

**Reporting rule.** Cycle counts stay the primary metric, because they do not depend on the FPGA. When G10 reports wall time for B4 and B5, each core uses its own closed frequency: 100 MHz for PicoRV32, 62.5 MHz for B5P and 45.45 MHz for B5. They are never all reported at 100 MHz. On the smoke stream (§4) this gives 4.77 ms per hop for B4, 1.78 ms for B5P and 0.90 ms for B5. This is SYNTH evidence for the cores alone, not a timed SoC.
