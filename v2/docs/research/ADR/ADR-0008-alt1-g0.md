# ADR-0008: Alt-1 (hardware exact-streaming state engine + memory feed): G0 result

- **Date:** 2026-12-03
- **Direction:** Alt-1, chosen by the user on 2026-12-03.
- **Status:** CONDITIONAL GO, proposed. Human approval is required on the three points in "Decision" below.
- **Reviewer:** pending.

## Evidence

| ID | Class | What was measured | Result |
|---|---|---|---|
| EV-A1-FEED-V1 | SIM (xsim, unmodified 1.0 RTL plus the sky130 SRAM model) | Fault-V 1.0 DOT4 accelerator and DMA service interval | 7.01 cycles per group at steady state (0.57 MAC/cycle, 14% of peak) with DMEM delay 1; 9.02 cycles with delay 2. A single-group job takes 14 cycles. DMA: 6.0 cycles per word. All 6 lengths match the TB reference (`errors=0`). The historical 1.0 regression log independently gives the same slope (7373−212)/1023 = 7.0. |
| EV-A1-ENGINE | SIM (xsim, 4× sky130 1rw1r SRAM models) | `fv2_dot_engine` microprototype: A stream on port0, B stream on port1 (read-only) | **1.01–1.02 cycles per group, 3.91–3.95 MAC/cycle (98–99%)** for long dot products, FC rows, conv slides, and A and B in the *same* bank. Adverse cases: writes in A's bank at G=2 gives 1.52 cycles per group (66%); G=1 gives 1.33 (75%). Output: 0 errors. Mutants: 3 of 4 killed; e1 is an equivalent mutant (`l1` is used only when `v1 == ra_en`). |
| EV-A1-OOC | ROUTED-OOC (Vivado 2022.2, xc7z020, 10 ns) | Engine compared with the 1.0 accelerator, same flow, memories excluded | Engine: 540 LUT, 311 FF, 0 DSP, WNS +3.624 ns. 1.0 accelerator: 1,015 LUT, 435 FF, 3 DSP, WNS +0.523 ns. **Caveat:** the engine lacks the 1.0 job registers and the range/overlap/conflict validation, so the comparison is not like-for-like until those are added. |
| EV-A1-COST | THEORETICAL (measured A0 interval, historical job overhead, 729 swept points) | L2 cycles per window, fault9 models, hops 32–256 | See below. |
| EV-A1-LIT | Full text (arXiv HTML) | StreamiNNC, TinyDéjàVu v1/v2, ACCO, SSR, StreamingDPD, US11200889 | See RELATED_WORK §Alt-1. UltraTrail, Giraldo et al. and TCN-CUTIE are **unavailable** (fetch refused, 403, or arXiv id not verified). |

## Cost-model ratios (nominal [min–max over 729 points])

| Model | hop | HW state / SW state (same engine) | vs B6-HW (engine, no reuse) | vs B7-SW on 1.0 hardware |
|---|---|---|---|---|
| GAP | 32 | **1.42 [1.09–1.91]** | 26.7 | 26.5 [8.2–44.0] |
| GAP | 64 | **1.23 [1.05–1.52]** | 14.8 | 26.8 |
| GAP | 128 | 1.12 [1.03–1.28] | 7.8 | 26.9 |
| GAP | 256 | 1.06 [1.01–1.15] | 4.0 | 27.0 |
| flat | 32 | 1.13 [1.03–1.27] | 9.2 | 13.3 |
| flat | 128 | 1.08 [1.02–1.16] | 5.2 | 19.3 |

**Known bias in favour of HW state.** The SW-state baseline is not allowed to overlap CPU descriptor and ring work with engine compute; a double-buffered firmware would hide part of that overhead. The per-window ring-management cost (50–300 cycles) is assumed, not measured. Both must be measured on real RTL and firmware before any claim is made.

## Interpretation

1. **Most of the speed comes from known engineering:** a descriptor-driven multi-output engine instead of one CPU job per output, plus a decoupled dual-port feed. This gives 5–27× against the reuse-capable 1.0 baseline. It is creditable as engineering (and uses fewer LUTs), but it is not novel in itself (SSR/Gemmini-class feeders, DMA descriptors).
2. **Exact reuse** gives 4–27× over dense execution on the same engine. It is prior art in software, but none of the papers read in full states bit-exact integer streaming, any invalidation for resets or gaps, or a hardware implementation. This is the candidate novelty, D-A1.
3. **The HW state engine's own performance contribution** clears 1.2× only in the small-hop, fully reusable (GAP) regime, where reuse has made per-hop compute so small that state and control management dominate. This is a second "Amdahl shift" observation. Its other contribution is correctness: stale reads are impossible by construction, and invalidation is automatic.

## Decision (requires human approval)

1. Proceed to G1 with Alt-1 as a **verified exact-streaming SoC with a co-designed memory feed**.
   - Engineering targets (E rows) look reachable.
   - Research claim R03 (≥ 1.20× against the strongest exact-streaming baseline on the new SoC) is **INDETERMINATE**. It is plausible only for small hops with reusable heads, and must be measured against an optimized, overlap-capable firmware baseline.
   - The thresholds are not lowered. If R03 fails, the project ends as ENGINEERING_COMPLETE / RESEARCH_NOT_SUPPORTED.
2. **Primary workload registration.** The hop sweep 32, 64, 128 and 256 is reported in full, with no cherry-picking. The primary hop must be justified by an application latency requirement (for example, at 12 kHz a hop of 64 is a 5.3 ms update), not chosen because it is the most favourable regime.
3. **Remaining G0 items before GO:**
   - Find accessible full texts of UltraTrail, Giraldo et al. and TCN-CUTIE (IEEE Xplore DOIs), or record them as unavailable.
   - Measure the firmware ring-management cost on the 1.0 CPU, using the repo assembler on xsim.

## Human decision (2026-12-03)
The user approved "核准進 G1": Alt-1 enters G1 under the conditions above. R03 is unchanged and may end NOT_SUPPORTED. The full hop sweep is reported. The G0 carry-over items (three unavailable full texts, measured firmware ring cost) are tracked as G1 tasks.
