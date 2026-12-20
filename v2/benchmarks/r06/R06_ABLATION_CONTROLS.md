# R06: ablation and strong controls (2026-12-20)

R06 asks for ablation, an independent audit and strong controls behind the core claims, and an ASIC same-capacity Pareto
benefit. The ASIC part is in `asic/r06/R06_SAME_CAPACITY.md` (EV-R06-ASIC). This file covers the ablation and the
controls. The independent audit is `docs/reviews/R06_AUDIT.md` (Codex, recompute from the 1,992 raw records, 0 differences over 0.1%); this file was corrected after it on 2026-12-20.

Evidence class: all cycle ratios are **SIM** (G10 frozen cycle medians, per-unit paired; xsim for the SoC configurations, Icarus/vvp for B4). Board rows are BOARD_MEASURED, FPGA resources ROUTED, formal results FORMAL, and the ASIC energy and work-per-area projections ASIC_ESTIMATED; they are labelled where they appear. No run was repeated and no verdict changes:
R01/R05 stay SUPPORTED, R02/R03/R04 stay NOT_SUPPORTED.

- Script: `benchmarks/r06/ablation.py` reads only `evidence/g10/summary.json` and refuses it unless its sha256 is the
  frozen `3b9d85b7…` (analysis sha `19b01477…`). Output `evidence/r06/ablation.json`.
- "Registered" cells: the speech cells with 30 units (kws10, not `limited`). "All" adds pu3/f9 (`limited`, fewer than 30
  units; no G10 verdict uses them).

## Core claims under test

1. **C1 (H-R, R01/R05):** exact reuse of causal state across overlapping windows cuts L2 latency and MACs, under the same
   SRAM, model and engine.
2. **C2 (H-R2, Theorem R):** the hardware state is bit-exact to full recomputation, including reset and gap invalidation.
3. **C3 (R06 ASIC), restricted after the audit:** at the same SRAM capacity (36 KiB), process (sky130 TT) and clock (25 MHz), H2 beats the 1.0 chip on the three efficiency objectives speed (SIM cycles), energy per inference and work per die area (both ASIC_ESTIMATED), **at the cost of 20% more die area and 25% more active power**. It is not a dominance claim on raw area or power.

The negative claims (R02 certificate, R03 HW/SW co-design ≥ 1.20, R04 equal-resource Pareto) are reported as
NOT_SUPPORTED and are not core claims.

## Ablation (L2(base)/L2(cand); > 1 means the candidate is faster)

All configurations run on the same 2.0 SoC with the same model parameters per cell and the same SRAM budget. The memory images are not literally identical: B7 uses a different buffer layout (primary cell 18,416 B vs B10 16,976 B of 18,432 B; identical 15,008 B weights and 328 B biases), B6 re-sums the GAP head, and B8/B9 enable the certificate hardware and fallback (ADR-0024 §2, ADR-0025, ADR-0026).

| Factor | Pair | Registered (geomean, n) | All cells (geomean, min-max, n) |
|---|---|---|---|
| Reuse, firmware-managed | B6 → B7 | **15.09×**, 5 | 9.42×, 3.14-31.47×, 15 |
| Hardware state engine on top | B7 → B10 | **1.154×**, 5 | 1.140×, 0.836-1.530×, 15 |
| Both (registered R01 pair) | B6 → B10 | **14.11×**, 6 | 10.23×, 3.75-34.50×, 16 |
| Certificate on hardware reuse | B10 → B9 | 0.985×, 2 | 0.941×, 0.888-0.989×, 7 |
| Certificate + HW state vs firmware reuse | B7 → B9 | 1.125×, 2 | 1.079×, 0.743-1.451×, 7 |
| Certificate on dense | B6 → B8 | 0.999×, 2 | 0.996×, 0.994-1.000×, 7 |

Primary cell (kws10_primary_flat, hop 256): reuse 31.47× × HW state 1.096× = 34.49×, against 34.50× measured directly. For
all 15 cells where both factors exist, the product matches the direct B6 → B10 median to within 0.1% (largest residual 0.087%, pu3_flat hop 64). Medians of ratios need not multiply exactly, and the aggregate rows use different cell sets, so the aggregates cannot be multiplied.

**What the ablation says**
- The B6 → B7 step gives most of the gain. In log terms it accounts for 80-106% of the B6 → B10 speedup (primary cell 97.4%; above 100% means the hardware step lost ground). This matches R03: most of the gain comes with reuse, not with hardware/software co-design. It is not a pure causal attribution to the algorithm: the B6 → B7 step also changes replay I/O, EPOCH handling, buffer work and GAP handling.
- The hardware state engine adds 1.10-1.53× on most cells. It loses on one cell (pu3_flat hop 32, 0.836×) and is even on
  another (pu3_flat hop 64, 1.004×).
- The certificate never pays for itself on its own in the 7 tested flat cells (B10 → B9 max 0.9893×, B6 → B8 max 0.9996×): R02 NOT_SUPPORTED. This does not show a significant loss in every cell. Most of
  the gain in B7 → B9 comes from the hardware state, not the certificate.
- Outside the 2.0 SoC, B10 against the 1.0 and external cores (pu3/f9, 10 cells, geomean of cycle ratios): B0 546×,
  B1 16.8×, B2 13.2×, B3 53.0×, B4 PicoRV32 40.9×, B5P CV32E40P 9.2×, B5 CV32E40P+XPULP 3.5× (min 1.03×). All 70 medians exceed 1. The closest
  cell (B5, pu3 GAP hop 32, 1.031×) is below the 5% improvement criterion, so it is not a claimed difference. These are descriptive cycle ratios on `limited` cells; B0-B5 run on preloaded DMEM and their units can span different windows, and there is no speech comparison.

## Strong controls

| Claim | Control | Why it is strong | Result |
|---|---|---|---|
| C1 | **B7**, firmware-managed exact reuse on the same engine (registered strongest exact-streaming baseline, H-J/H-J2) | Same SoC, engine, model parameters and SRAM budget. Optimisation effort matched as a design aim, not proven optimal: constant job table, no per-job address arithmetic for layers 0..L−2 (the last conv layer's destination is still computed per job, `fv2_b7.c` lines 71-84), one sticky error check per hop (ADR-0025 §3). The keep-region moves (6 + 16 + 0 words) happen before the stamp, outside B7's L2, which favours B7; ADR-0025 estimates about 30 cycles for buffer 0 alone, and the total is not measured | B10 is 1.096× on the primary cell (CI [1.093, 1.101], 30/30). It is faster, but below the registered 1.20, so R03 is NOT_SUPPORTED. C1's reuse gain is carried by B7 itself (B6 → B7 31.5×). |
| C1 | **B6**, dense full-window recompute | Same SoC/engine/model parameters/SRAM. The 8,192-sample speech history plus the weights do not fit 18 KiB, so the host resends each window (ADR-0025 §2). Other tilings or schedules were not explored, so it is not shown to be the only or the fastest exact dense implementation | 34.50×, CI [34.40, 34.63], 30/30, exact: R01 SUPPORTED |
| C1 | **B5 CV32E40P + XPULP** (strongest external core, SIMD DSP extensions) | Industrial core with packed-SIMD MAC; clock is core-only OOC, which is optimistic for B5 | B10 3.5× geomean, 1.03× in the closest cell; ahead in all 10 cells |
| C2 | **Independent oracle**: full recompute in Python/NumPy (`reference/oracle.py`) | Separate compute from the hardware path (it shares the inputs and the model); it compares every logit and the class on non-certified hops, and the class only on certified hops | 1,356/1,356 OK records exact on every hop; 0 MISMATCH |
| C2 | **Second independent oracle** (ecosystem, 2026-12-12, receipt k8-g10-board-audit-20261212T145559Z-e9875c7f) | Separate repository, reads only git objects, its own NumPy oracle from the held-out WAVs | 13,312/13,312 hops exact for B10/B7/B6 on the board; 15/15 mutants killed, 0 surviving |
| C2 | **Formal and mutation controls** (FORMAL / SIM) | Ring Lemma W proved for bounded inputs at W = 6 and 8; engine P1-P9 bounded to depth 36 at P = 1 and 4 (ADR-0020); no unbounded whole-engine proof | Formal mutants f6/f7/f8 fail their target properties P8a/P6/P7 (ADR-0017) and e5 fails (ADR-0016). Simulation mutants: 3 of 4 killed, e1 is equivalent (ADR-0016) |
| C3 | **H1**, the 1.0 chip at the same 36 KiB SRAM, sky130 TT, 25 MHz and LibreLane image family | The 1.0 chip is the predecessor at identical memory capacity; matching tools do not prove identical end-to-end signoff procedures | H2 13.2× faster (SIM), an estimated 10.6× less energy per inference and 11.0× work per die area (ASIC_ESTIMATED), ahead in 10/10 `limited` pu3/f9 cells; H2 has 1.20× the die area and 1.25× the active power (ROUTED). Energy uses each chip's own workload power, not same-workload activity, so the energy ratio is conditional on that power ratio (the weakest cell breaks even only at an H2/H1 power ratio of 4.89×) |

**Registered confounders (hypotheses.yaml H-R) and how they were handled**
- *Easy dataset.* The primary task is 10-class speech (INT8 test accuracy 65.7% over 239 test speakers and 4,074 clips; 30 speakers supply the timing), not the trivially separable CWRU 0.007 in. This answers the easy-data concern; it does not prove generality (G10b, ADR-0037, adds a third domain).
- *Cold-window share.* L2 excludes the first 3 warm-up hops (E47); cold start is reported separately as L4 (G10 §5.3, B10 25,150 cycles, image load excluded). Three hops do not remove every partial window: B6 reaches its steady 615,330 cycles only at hop 32.
- *Ring tag overhead and CPU-side control overhead.* Only in-boundary work is counted. B10/B9 stamp after the ring copy, B6/B8 before EPOCH and the FIFO replay (`fv2_main.c` lines 167-203), and B7's keep moves fall outside its L2. The supplementary L3 interval (all work between headers) gives B6/B10 27.5× and B7/B10 1.025×; it includes other work and cannot isolate the keep cost. L1, traffic bytes and stack peaks were not collected (G10 §7; G10b §5 adds them).
- *Measurement artefact.* On the board, the B7 and B10 L2 equal the frozen SIM L2 cycle for cycle on all 13,312 hops (G10 §5.5).

**Known weaknesses (kept, not hidden)**
- B6 needs the host to resend each window, because the history does not fit in the SRAM budget. On the board its L2 therefore includes host wait time, and only exactness is checked there (G10 §5.5); the B6 ratio is SIM.
- External and 1.0 baselines are measured with data preloaded to DMEM, while B10 streams. B4 and B5 clocks are core-only OOC, which is optimistic for them. These comparisons cover pu3/f9 only (`limited`).
- The 1.0 accelerator is left unused inside the K4 SoC (1,286 LUT, G10 §5.1). This makes the 2.0 FPGA resources look larger, not smaller.
- The certificate (B8/B9) was not built on the FPGA, so only SIM exists for it.
