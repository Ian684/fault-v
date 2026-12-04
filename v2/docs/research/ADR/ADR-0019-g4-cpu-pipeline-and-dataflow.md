# ADR-0019: G4 — CPU pipelining and dataflow candidates (D0 / D1 / D2)

- **Date:** 2026-12-04
- **Correction (2026-12-04, G5):** the first version of this ADR used hop 128 for the speech model. The frozen primary hop is **256 samples = 32 ms at 8 kHz** (ADR-0011, `freeze_g1.json`). The speech numbers below are re-measured at hop 256, and the real-time budget is restated. The decision does not change.
- **Status:** ACCEPTED. The engine default is D1. D2 is kept as a parameter (`P=4`) for the G7 SoC design-space exploration.

## 1. CPU: removing the single-cycle multiply paths (follow-up required by ADR-0018)

`rtl/v1_zmmul_p` is a copy of the G3 core. The G3 core and 1.0 are unchanged. Three changes, each re-timed:

| Step | Change | OOC WNS @10 ns | Fmax |
|---|---|---|---|
| G3 core (C-zm) | — | −7.698 ns | ~56 MHz |
| 1 | `custom_exec`: products registered (EU_MUL / EU_MUL2) before every sum, accumulate and requant | −5.131 ns | ~66 MHz (the critical path moved to the Zmmul ALU multiply) |
| 2 | Zmmul: the three 32×32 ALU multipliers are replaced by one 33×33 signed multiplier on `a_reg`/`b_reg`, with registered operands and two product stages. The FSM spends ST_MUL_A..C before ST_ALU_EXEC | −2.915 ns | ~77 MHz (DSP 18 → 10; critical path: the RQNT8 requant chain) |
| 3 | RQNT8 requant split into EU_RQ_MAG (\|scaled\|), EU_RQ_RND (round, shift), EU_REQUANT (sign, zp, clamp) | **−1.064 ns** | **~90 MHz** |

After step 3, the worst path outside `custom_exec` is −0.313 ns (`ir` → ALU → `aluout`, ~97 MHz). Another custom stage could therefore gain at most about 7%, and it would cost one cycle on every custom op, so I stopped here.

**Verification of the final core:**
- `custom_exec` differential vs the 1.0 unit: 200,432 ops, all 12 opcodes, 432 corner combinations plus random operands, random response backpressure: **0 mismatches**. Negative control: a stale DOT8 phase-select mutant gives 11,029 mismatches.
- ISA differential vs the independent ISS: 30 programs, 10,174 retired (1,226 MUL), **0 mismatches**. 10/10 directed cases PASS. Negative control: a MULH-signedness mutant fails (2/5 programs).
- 1.0 regression suite: all PASS (cycle CSVs differ from 1.0, as expected, because custom ops are now longer).
- B1/B3 firmware: 16/16 classes in every mode.

**Cost and benefit** (fault9_v1, hop 128, steady cycles/window; time at each core's OOC Fmax):

| | G3 C-zm @56 MHz | G4 C-zm-p @90 MHz | PicoRV32 B4 @148 MHz |
|---|---|---|---|
| B1 GAP stream | 276,487 → 4.89 ms | 280,839 (+1.6%) → **3.11 ms** | 608,113 → 4.10 ms |
| B1 flat stream | 358,877 → 6.36 ms | 365,021 (+1.7%) → **4.04 ms** | 927,113 → 6.25 ms |
| B3 GAP plain C | 795,194 | 829,802 (+4.4%) | — |
| LUT / FF / DSP | 2,734 / 1,559 / 18 | 2,675 / 1,761 / 10 | 1,433 / 844 / 4 |

This reverses the G3 negative finding. At its own clock, the 2.0 host core is now 1.32× (GAP) and 1.55× (flat) faster per window than PicoRV32, on fewer DSPs than C-zm. The comparison is OOC only. G7 must re-measure it with SRAM macros and the SoC interconnect.

## 2. Dataflow candidates (E21)

The analytic model (`scripts/g4_dataflow_model.py`, THEORETICAL, assumptions printed) gives the per-hop work of the frozen models. On the primary speech model at hop 256:
- One hop is about 52k MACs, which D0 does in about 13.4k engine cycles.
- The CPU work around the MACs dominates: requant, ReLU and int8 store of every output, about 58.9k cycles under the stated CPU assumptions.

So the candidates attack the work **around** the MACs as well as the MACs themselves:

- **D0:** the G2 M2 engine. Raw int32 out, scalar bias, one descriptor per output channel, CPU requant.
- **D1** (`fv2_dot_engine2`, P=1): one descriptor per position (M = Cout).
  - The bias table is read on the A port, 1 cycle per output.
  - Bias + RQNT8 (exact 32×16 product, round half away from zero, clamp) + ReLU run in a 4-stage pipeline.
  - Four int8 outputs are packed per word, in the next layer's input layout.
  - fc2 stays raw int32. Validation adds ALIGN (cause 4, P=4 only).
- **D2** (P=4): D1 with 4 output-channel lanes.
  - One input word is broadcast to the lanes.
  - Weights are lane-interleaved, so each cycle's 4 weight reads hit 4 distinct banks (`addr % 4`). The testbench checks this every cycle: 0 conflicts.

**Same-clock, same-flow implementation** (OOC P&R, xc7z020, 10 ns, AW = 14, memories outside):

| | LUT | FF | DSP | WNS |
|---|---|---|---|---|
| D0 | 725 | 423 | 2 | +3.112 ns |
| D1 | 1,272 | 670 | 4 | +0.992 ns (see correction below) |
| D2 | 4,601 | 1,873 | 10 | +0.555 ns (see correction below) |

**Timing correction (G5, ADR-0020).** The D1/D2 figures above timed the descriptor validation only from unconstrained input ports, which OOC does not constrain. With registered descriptor inputs the validation path fails: D1 −3.007 ns, D2 −3.702 ns. The G5 engine samples the descriptor, registers the span multiplies and registers the check (`accept` needs `start` held for 4 cycles). The final OOC results are D1 1,404 LUT / 1,230 FF / 4 DSP, **+1.028 ns**, and D2 4,552 / 2,444 / 10, **+0.570 ns**. D0 is unchanged (725 / 423 / 2, +3.112 ns). The Pareto ranking and the decision do not change.

**Measured on real models** (SIM; one hop of the streaming schedule; every word checked against the contract re-derivation, whose class equals `Oracle.window`):

| Model | D1 engine cycles | D1 MAC/cycle (util) | D2 engine cycles | D2 MAC/cycle (util) | Writes |
|---|---|---|---|---|---|
| speech flat s1 (primary), hop 256 | 14,282 | 3.67 (91.7%) | 3,904 | 13.42 (83.9%) | 194 |
| fault9_v1 GAP s2 | 3,521 | 2.95 (73.7%) | 1,236 | 8.40 (52.5%) | 121 |

The analytic model predicted 14,186 / 3,804 cycles for speech, within 0.7% / 2.6% of the measurement. Utilization while issuing is 99.5–100%. All losses are per-descriptor fill, drain and requant latency plus bias cycles, so they concentrate in small-G layers (fault9 conv1, G = 2: 47% for D1, 24% for D2). Write-queue stalls: 0 (D1), 2–4 cycles (D2).

## 3. Pareto and decision

Per hop on the primary model:
- Engine cycles are measured.
- D0 engine cycles come from the model, calibrated by the G2 measurement of 1.01 cycles/group.
- CPU cycles are THEORETICAL: 70 per CPU-requantized output and 90 per descriptor.

| | engine + CPU cycles | engine LUT | (core + engine) LUT × cycles |
|---|---|---|---|
| D0 | ~13.4k + ~58.9k = ~72.3k | 725 | 246 M |
| D1 | 14.3k + ~3.9k = ~18.2k | 1,272 | 72 M |
| D2 | 3.9k + ~3.9k = ~7.8k | 4,601 | 57 M |

- D0 is dominated by D1.
- D1 and D2 are both Pareto points.
- D2 needs a 4-bank interleaved weight memory, which is a change to the SoC memory system. D1 needs nothing beyond the existing dual-port feed.
- Every candidate uses far less than the real-time budget: a hop is 32 ms at 8 kHz, about 2.9M cycles at 90 MHz. So the gain shows up as active duty cycle (energy), not feasibility.

**Decision:**
- Integrate **D1** in G5/G7.
- Keep `P` as a design-space knob. D2 is re-evaluated in G7 with real banked SRAM and power.

## 4. Bugs found and limits

- **Bug (found by the extreme-value jobs, fixed):** in P=4 raw mode, the write-queue slot `q_tail + k` was evaluated at 32-bit width and did not wrap modulo the queue depth, so pushes past the end were silently dropped. The real-model jobs passed by alignment luck. The failing log is kept (`engine2_ext_p4_before_qwrap_fix.log`), and mutant m3 reintroduces the bug.
- **Testbench bug (fixed):** one RANGE error case used a valid footprint (G=1, `a_stride` 0).
- **Limit — GAP fc1:** it stays on the CPU in this architecture, because the frame sum does not fit int8.
- **Limit — CPU costs:** the CPU-side costs of D1/D2 are modelled, not measured. G7 measures them in the SoC.
- **Limit — speech input:** the speech job set (one hop of 256 samples: 32 + 8 + 1 conv positions, fc1, fc2) uses a seeded pseudo-random int8 stream. Numerics do not depend on the data, and the CWRU set uses the real stream.
- **Limit — formal:** the engine2 formal harness (P1–P8 style) has not been written yet. It is tracked for G5.
- **Next optimisation:** a multi-position descriptor or descriptor FIFO to amortise per-descriptor fill/drain in small-G layers.
