# R06: ablation and strong controls (2026-12-20)

R06 asks for ablation, an independent audit and strong controls behind the core claims, and an ASIC same-capacity Pareto
benefit. The ASIC part is in `asic/r06/R06_SAME_CAPACITY.md` (EV-R06-ASIC). This file covers the ablation and the
controls. The audit is in `docs/reviews/R06_AUDIT.md`.

Evidence class: **SIM** (G10 frozen xsim cycle medians, per-unit paired). No run was repeated and no verdict changes:
R01/R05 stay SUPPORTED, R02/R03/R04 stay NOT_SUPPORTED.

- Script: `benchmarks/r06/ablation.py` reads only `evidence/g10/summary.json` and refuses it unless its sha256 is the
  frozen `3b9d85b7…` (analysis sha `19b01477…`). Output `evidence/r06/ablation.json`.
- "Registered" cells: the speech cells with 30 units (kws10, not `limited`). "All" adds pu3/f9 (`limited`, fewer than 30
  units; no G10 verdict uses them).

## Core claims under test

1. **C1 (H-R, R01/R05):** exact reuse of causal state across overlapping windows cuts L2 latency and MACs, under the same
   SRAM, model and engine.
2. **C2 (H-R2, Theorem R):** the hardware state is bit-exact to full recomputation, including reset and gap invalidation.
3. **C3 (R06 ASIC):** at the same SRAM capacity, process and clock, H2 is Pareto-better than the 1.0 chip.

The negative claims (R02 certificate, R03 HW/SW co-design ≥ 1.20, R04 equal-resource Pareto) are reported as
NOT_SUPPORTED and are not core claims.

## Ablation (L2(base)/L2(cand); > 1 means the candidate is faster)

All configurations run on the same 2.0 SoC with the same model image and SRAM budget; only state management or the head
differs (ADR-0025, ADR-0026).

| Factor | Pair | Registered (geomean, n) | All cells (geomean, min-max, n) |
|---|---|---|---|
| Reuse, firmware-managed | B6 → B7 | **15.09×**, 5 | 9.42×, 3.14-31.47×, 15 |
| Hardware state engine on top | B7 → B10 | **1.154×**, 5 | 1.140×, 0.836-1.530×, 15 |
| Both (registered R01 pair) | B6 → B10 | **14.11×**, 6 | 10.23×, 3.75-34.50×, 16 |
| Certificate on hardware reuse | B10 → B9 | 0.985×, 2 | 0.941×, 0.888-0.989×, 7 |
| Certificate + HW state vs firmware reuse | B7 → B9 | 1.125×, 2 | 1.079×, 0.743-1.451×, 7 |
| Certificate on dense | B6 → B8 | 0.999×, 2 | 0.996×, 0.994-1.000×, 7 |

Primary cell (kws10_primary_flat, hop 256): reuse 31.47× × HW state 1.096× = 34.49×, against 34.50× measured directly. For
all 15 cells where both factors exist, the product matches the direct B6 → B10 median to within 0.1%.

**What the ablation says**
- Reuse gives most of the gain. In log terms it accounts for 80-106% of the B6 → B10 speedup (primary cell 97.4%). This is
  the same conclusion as R03: the gain comes from the reuse algorithm, not from hardware/software co-design.
- The hardware state engine adds 1.10-1.53× on most cells. It loses on one cell (pu3_flat hop 32, 0.836×) and is even on
  another (pu3_flat hop 64, 1.004×).
- The certificate never pays for itself on its own (B10 → B9 ≤ 0.989×, B6 → B8 ≤ 1.000×): R02 NOT_SUPPORTED. Most of
  the gain in B7 → B9 comes from the hardware state, not the certificate.
- Outside the 2.0 SoC, B10 against the 1.0 and external cores (pu3/f9, 10 cells, geomean of cycle ratios): B0 546×,
  B1 16.8×, B2 13.2×, B3 53.0×, B4 PicoRV32 40.9×, B5P CV32E40P 9.2×, B5 CV32E40P+XPULP 3.5× (min 1.03×). B10 is ahead in
  every cell against every baseline.

## Strong controls

| Claim | Control | Why it is strong | Result |
|---|---|---|---|
| C1 | **B7**, firmware-managed exact reuse on the same engine (registered strongest exact-streaming baseline, H-J/H-J2) | Same SoC, engine, model image and SRAM budget; equal optimisation effort (constant job table, no per-job address arithmetic, one sticky error check per hop; ADR-0025 §3); the stamp placement favours B7 by about 30 cycles (≈ 0.2%) | B10 is 1.096× on the primary cell (CI [1.093, 1.101], 30/30). It is faster, but below the registered 1.20, so R03 is NOT_SUPPORTED. C1's reuse gain is carried by B7 itself (B6 → B7 31.5×). |
| C1 | **B6**, dense full-window recompute | Same SoC/engine/model/SRAM; it is the only exact dense option under the 18 KiB budget, since the history does not fit on chip (ADR-0025 §2) | 34.50×, CI [34.40, 34.63], 30/30, exact: R01 SUPPORTED |
| C1 | **B5 CV32E40P + XPULP** (strongest external core, SIMD DSP extensions) | Industrial core with packed-SIMD MAC; clock is core-only OOC, which is optimistic for B5 | B10 3.5× geomean, 1.03× in the closest cell; ahead in all 10 cells |
| C2 | **Independent oracle**: full recompute in Python/NumPy | Shares no code with the hardware path; it compares every logit and the class on non-certified hops | 1,356/1,356 OK records exact on every hop; 0 MISMATCH |
| C2 | **Second independent oracle** (ecosystem, 2026-12-12, receipt k8-g10-board-audit-20261212T145559Z-e9875c7f) | Separate repository, reads only git objects, its own NumPy oracle from the held-out WAVs | 13,312/13,312 hops exact for B10/B7/B6 on the board; 15/15 mutants killed, 0 surviving |
| C2 | **Formal and mutation controls** | Ring Lemma W proved exhaustively for W = 6 and 8; engine P1-P9 bounded; the stale-completion mutant fails its property (ADR-0016, ADR-0017, ADR-0020) | Every planted mutant is caught by its target property |
| C3 | **H1**, the 1.0 chip at the same 36 KiB SRAM, sky130 TT, 25 MHz and tool image | The 1.0 chip is the predecessor at identical memory capacity, signed off with the same flow | H2 13.2× faster, 10.6× less energy per inference, 11.0× work per die area, ahead in 10/10 cells (EV-R06-ASIC) |

**Registered confounders (hypotheses.yaml H-R) and how they were handled**
- *Easy dataset.* The primary task is 10-class speech (INT8 test accuracy 65.7%, 30 test speakers), not the trivially separable CWRU 0.007 in.
- *Cold-window share.* L2 excludes the first 3 warm-up hops (E47); cold start is reported separately as L4 (G10 §5.3, B10 25,150 cycles).
- *Ring tag overhead and CPU-side control overhead.* Both sit inside L2, which runs from after the hop's input copy to the output class word on the SoC.
- *Measurement artefact.* On the board, the B7 and B10 L2 equal the frozen SIM L2 cycle for cycle on all 13,312 hops (G10 §5.5).

**Known weaknesses (kept, not hidden)**
- B6 needs the host to resend each window, because the history does not fit in the SRAM budget. On the board its L2 therefore includes host wait time, and only exactness is checked there (G10 §5.5); the B6 ratio is SIM.
- External and 1.0 baselines are measured with data preloaded to DMEM, while B10 streams. B4 and B5 clocks are core-only OOC, which is optimistic for them. These comparisons cover pu3/f9 only (`limited`).
- The 1.0 accelerator is left unused inside the K4 SoC (1,286 LUT, G10 §5.1). This makes the 2.0 FPGA resources look larger, not smaller.
- The certificate (B8/B9) was not built on the FPGA, so only SIM exists for it.
