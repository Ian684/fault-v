# ADR-0006: Harder pilot (CWRU fault9 cross-load) and the GAP-head threat

- **Date:** 2026-12-03
- **Status:** ACCEPTED as evidence. It feeds the G0 verdict.
- **Human direction:** the user chose option (a) on 2026-12-03.
- **Reviewer:** pending.

## Problem

The first pilot (CWRU 4-class) reached 100% accuracy, which made it too easy to judge the method. G0 also needs to check whether a head that is fully reusable and position-invariant (global average pooling, GAP) makes the certified head (C2) pointless.

## Data

CWRU 12 kHz drive-end data, 9 fault classes: inner race (IR), ball (B) and outer race at 6 o'clock (OR@6), each at fault diameters 0.007, 0.014 and 0.021 in. Every file comes from the same 12 kHz table.

The normal class is excluded. The CWRU pages do not state the sample rate of the normal files. Indirect evidence, assuming 12 kHz: the largest 20–200 Hz peak of 97.mat is at 3.00× the shaft rate; under a 48 kHz assumption the ratio would be 5.39×.

Split by motor load, as in ADR-0002 (test load sealed). Files: 36 `.mat`, all hashed in `data/cwru/SHA256SUMS`.

## Experiment

- Same conv backbone for both heads: flat head (FC1 over 32×16 frame-major features) vs GAP head (FC1 over the per-channel sum of the 32 frames).
- 3 seeds each, 20 epochs, PTQ to INT8.
- Hop 128. Oracle spot-check of every 20th window: 2,592 of 2,592 exact. Certificate mismatches: 0.

Evidence: `g0_harder_20261203T080801Z_5285416a`. The earlier run `g0_harder_20261203T080605Z_b5169242` is superseded because the script was edited mid-run; it is kept and marked.

## Results (tune split, warm windows)

| | Flat head | GAP head |
|---|---|---|
| INT8 accuracy, mean (min–max) | 0.899 (0.854–0.955) | **0.928 (0.920–0.936)** |
| Work per window, B7 | 18,576 | **10,768** |
| Pairwise certificate | cert 91.6%; B9/B7 = 0.85 (opw1), 0.68 (opw2) | n/a |
| Per-class-interval certificate | B9/B7 = 0.96–1.03 (opw1) | n/a |
| Ideal free bound (bound cost 0) | B9/B7 = 1.11–1.17 | n/a |

## Decision and consequences

On bearing vibration, the GAP head **Pareto-dominates** every flat head with or without the certificate. It is as accurate or more, and costs 1.73× less than flat B7 and 2.03× less than flat B9. So C2 has no role on this task, even with a free bound.

The cost of the pairwise certificate grows with K²: K = 9 gives 72 pairs and about 5.5 k bound operations per window. That removes the net benefit at 9 classes.

H-C and H-J are **not supported** on CWRU fault9. A second domain where temporal order matters (Speech Commands) is the last test of the C2 premise before NO_GO. If the GAP head also matches the flat head there, C2 is rejected for G0, and the core research direction has to change (see G00_REPORT).

## Correction after ADR-0009 (exporter tap-order bug), 2026-12-03

Every INT8 accuracy above was measured on models whose conv taps were reversed by the exporter. The models were re-exported from the same FP32 weights; all 12 pass the export consistency check. The fault9 hop-128 evaluation was re-run: `g0_harder_20261203T095401Z_0197052b`.

| | before fix | after fix |
|---|---|---|
| Flat head INT8 accuracy, mean (per seed) | 0.899 | **0.929** (0.889 / 0.957 / 0.941) |
| GAP head INT8 accuracy, mean (per seed) | 0.928 | **0.933** (0.922 / 0.945 / 0.930) |
| Best deployable B9/B7 | 0.96–1.03 | 0.97–1.03 |
| B9/B7 with an ideal free bound | 1.11–1.17 | 1.12–1.17 |

Oracle checks after the fix: 2,592 / 2,592 exact. Certificate mismatches: 0.

**Conclusion unchanged.** The GAP head is as accurate as the flat head and 1.73× cheaper.
