# ADR-0022: SoC integration, ABI v1, compiler and DSE (G7: E32–E35)

- **Date:** 2026-12-05
- **Status:** ACCEPTED

## 1. Decision

The 2.0 SoC (`rtl/soc/fv2_soc.sv`, module `fault_v_soc`) is the 1.0 SoC plus:
- the streaming sequencer `fv2_seq` (P=1, QD=8, W=16, `CERT_EN=0`) as a memory master and MMIO slave;
- the data memory and scratchpad as `fv2_mem_region` instances on the same sky130 SRAM macros;
- MMIO `fv2_seq_mmio` @0x2000_1000 and stream I/O `fv2_stream_io` @0x2000_2000.

It keeps every 1.0 port, address and instance name, so the frozen 1.0 testbenches run unchanged.

Default build: **C02** = baseline hardware + `-DFAST_GAP` firmware.

The interface is frozen as **ABI v1** (`spec/abi_v1.md`). The model-to-firmware tool is `tools/fv2c.py`, and the firmware is `runtime/fw2/`.

## 2. Memory sharing

- **Engine ports.** The engine reads A on port 0 and B on port 1 of each 2 KiB macro (port 1 was unused in 1.0). It writes on port 0 when A is not using the same bank in that cycle.
- **CPU access.** The CPU's data port is not ready while the sequencer is busy (`eng_owns`), so the CPU waits; it is never refused. Tested by mutant g3 with the `-DBUSY_TOUCH` firmware.
- **Address split.** Engine words 0..4095 map to DMEM and 4096..5119 to the scratchpad.
- **Why not P=4.** P=4 needs four consecutive-word A reads per cycle. The memory is banked by high address bits, kept for the 1.0 testbenches, and gives one A read. DSE C10 computed wrong logits from the first hop. `fv2_soc` now refuses `SEQ_P != 1` at elaboration (checked: xvlog reports "SEQ_P=4 unsupported").

## 3. Compiler and RAM plan (E32)

**Inputs and outputs.** `fv2c.py` takes the exported INT8 JSON and emits `fv2_model.h`, `dmem.hex`, `scratch.hex` and `manifest.json` (blob layout, sha256, budget, checks).

**Layout.** Blobs are placed largest-first: the primary speech model's 8 KiB FC1 block fragmented under first-fit.

**Hard rejections** (none approximated):
- unsupported graph;
- s > k;
- hop not a multiple of S;
- ring capacity ≥ 2^(W−2);
- K > 16;
- over capacity.

**RAM plan per region:**

| Region | Content | Primary speech flat | fault9 GAP (FAST_GAP) |
|---|---|---|---|
| IMEM 16 KiB | firmware code | 852 B | 1,200 B |
| DMEM top 2 KiB | firmware .data / .bss / stack | 324 / 0 / 1,724 B free | 264 / 64 / 1,720 B free |
| DMEM 14 KiB + scratch 4 KiB | weights, biases, rings, h, logits | 16,976 of 18,432 B | 3,400 B |

The linker script asserts at least 768 B of stack. The stack high-water mark is not measured.

**Tests.** `verify/soc/test_fv2c.py`:
- 6 accept cases, each with an independent layout check (regions, overlap, firmware region empty, Theorem R capacities, Lemma W bound);
- 5 reject cases (over capacity by 16 B, s > k, bad hop, W too small, K = 18).

All PASS.

## 4. Verification (E33, E34)

**1.0 regression on the final 2.0 SoC.**
- Boot, 744 stream runs (372 per mode, 46 resets each), loader priority, 6,000 arbiter transactions and SRAM banks all PASS.
- Stream CSVs are byte-identical to the zmmul_p run.

**New campaign** (`verify/state/e33_campaign.py`, fv2_seq + engine2 RTL against the full-recompute oracle).
- Definitions:
  - **case** = one checked hop;
  - **check** = one 32-bit word compared by the testbench.
- Scope: 14 fresh sets covering all three frozen model families (speech flat/GAP, fault9 flat/GAP, PU3 flat/GAP), with random and real streams, P = 1/4, W = 9/10/16, 42 epochs and 14 resets.
- Result: **12,460 cases, 1,670,320 checks, 0 mismatches.**

**End-to-end SoC.** Speech flat, fault9 GAP (default and FAST_GAP firmware) and every valid DSE configuration are bit-exact on every hop. One run also used a 301-cycle sensor gap.

**Mutants (E34).** 10/10 detected; the unmutated control passes every test; 0 build errors.

| Mutant | Detected by |
|---|---|
| g1 engine write accepted during an A read of the same bank | T1, T2 |
| g2 scratchpad offset off by one | T1 |
| g3 CPU data access granted while the sequencer owns memory | T1 (BUSY_TOUCH) |
| g4 port-1 data from the A bank select | T1, T2 |
| g5 status read returns the next word | T1, T2 |
| g6 command store completes before the sequencer accepts it | T1, T2 |
| g7 input load pops an empty FIFO | T2 (slow sensor) |
| g8 compiler drops the tap reversal | T1, T2 |
| g9 compiler rings 4 frames short | T1, T2, T3 |
| g10 compiler placement ignores the region end | T1, T3 |

g3 and g7 first **survived**. The tests did not exercise those paths: the firmware never touched DMEM while the sequencer was busy, and the testbench kept the FIFO full. Two test features were added:
- `-DBUSY_TOUCH`: a probe of DMEM and weights while polling;
- `SIN_GAP`: a slow sensor.

Both were then caught.

The G5/G6 sequencer mutant set grew to 11 (all killed). s9 (`cert_noabort`) first survived for the same reason: no test checked that the abort happened. The certificate sets now check a sentinel in the hidden buffer.

## 5. DSE (E35)

**Protocol.**
- Registry `evidence/g7/dse_registry.json` (13 configurations), written before any run.
- Raw table `dse_raw.csv`, failures included.
- xc7z020 OOC place and route at 10 ns. An FPGA SRAM stand-in (`rtl/fpga/sky130_sram_fpga.sv`) replaces the macro model only for synthesis.

| ID | Change | Valid | LUT | MHz | speech hop (cycles / µs) | fault9 hop (cycles / µs) |
|---|---|---|---|---|---|---|
| C01 | baseline | yes | 9,745 | 66.4 | 21,412 / 322 | 75,330 / 1,134 |
| **C02** | FAST_GAP firmware | yes | 9,745 | 66.4 | 21,412 / 322 | 34,567 / 521 |
| C03 | QD=4 | yes | 9,738 | 64.2 | 21,412 / 334 | 34,588 / 539 |
| C04 | QD=16 | yes | 9,779 | 62.5 | 21,412 / 343 | 34,567 / 553 |
| C05 | W=10 | no: speech rejected (ring 280 ≥ 2^8) | 9,866 | 61.7 | — | 34,567 / 560 |
| C06 | W=12 | yes | 9,456 | 64.5 | 21,412 / 332 | 34,567 / 536 |
| C07 | cert hardware, pair | yes | 13,032 | 62.3 | 21,412 / 344 | 34,567 / 555 |
| C08 | cert hardware, class | yes | 12,268 | 63.9 | 21,412 / 335 | 34,567 / 541 |
| C09 | core v1_zmmul | yes | 9,850 | 57.3 | 21,412 / 374 | 33,751 / 589 |
| C10 | P=4 | no: wrong logits (single A port) | 11,467 | 67.0 | — | — |
| C11 | firmware region 1 KiB | no: linker (stack floor) | — | — | — | — |
| C12 | 1.0 SoC (reference) | reference | 5,666 | 56.9 | no port | 276,487 / 4,858 |
| C13 | DMEM_DELAY=2 | yes | 9,744 | 64.7 | 21,504 / 333 | 35,568 / 550 |

**Findings.**
- **9 valid of 13 registered.**
- **Clock.** Every 2.0 configuration shares the same critical path: CPU instruction register → address decode → arbiter → BRAM write enable (18 logic levels). This path also limits the 1.0 SoC (−7.6 ns). So the 62–67 MHz spread across C01–C08 and C13 is placement noise, not an effect of QD, W or DMEM_DELAY. Only C09 (−7.5 ns) and C12 differ for real.
- **Cycles.** QD, W and the certified-head hardware do not change cycles. The firmware does: FAST_GAP cuts a fault9 hop 2.2×.
- **Against 1.0.** C02 needs **8.0× fewer cycles** per fault9 hop than 1.0 B1, or **9.3× less time** (66 vs 57 MHz). The cost is +4,079 LUT, +2,532 FF, +5 BRAM and +16 DSP.
- **Pareto** (LUT vs speech latency): C06, C01/C02.

**Choices.**
- W stays 16: W=12 saves 289 LUT but limits rings to < 1,024 frames, which rejects the speech hop-2048 sweep.
- `CERT_EN` stays 0 (ADR-0021). The cert hardware costs +2.5–3.3k LUT for no cycle gain on real speech.

## 6. Limits

- Timing is limited by the 1.0 CPU→memory path (all SoC configurations miss 10 ns). The fix belongs to G8 (register the data request) and is not attempted here.
- The DSE "µs per hop" values use OOC fmax estimates; they are not board measurements. Evidence class SYNTH + SIM.
- P=4 needs a word-interleaved memory, which would break the 1.0 testbenches' bank peeks. Not done.
- The firmware stack high-water mark is not measured.
- The SRAM FPGA stand-in returns old data on a same-address port-0 write / port-1 read in one cycle, where the macro model is undefined. The SoC never does this (Invariant I), and every SoC simulation uses the macro model.
