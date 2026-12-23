# G10b report: ECG (PTB-XL) third domain, ADR-0037

Evidence class: **SIM** (RTL simulation, cycles) for G10b-R / G10b-J and the LAB11 counters; accuracy is a model
property evaluated once on fold 10. G10b-X and the paired board timing are **BOARD_MEASURED** (see Board).

| Item | Evidence |
|---|---|
| Registration | ADR-0037, registered 2026-12-20 (stage 1); stage-2 freeze 0353f7b (`registry.json` frozen true, run order seed 20261209) |
| Exactness gate (tune fold) | `evidence/runs/g10b_gate_20261220T143133Z_74b09b1/`: 24/24 cells exact, 200/200 hops each, EPOCH at hop 100 |
| Frozen SIM run (fold 10) | `evidence/runs/g10b_frozen_20261221T015517Z_2f2a079/`: 720/720 cells OK, 0 failures; raw per-cell JSON (369.72 MB) in `data/derived/g10b/frozen/runs`, pinned by `raw_cells.sha256` |
| Fold-10 accuracy (once) | `evidence/runs/g10b_test_accuracy_20261221T015848Z_86d6433/` |

## Decision rows (pre-registered, ADR-0037 §6)

Primary cell: `ecg5_flat`, hop 32, L2 (cycles per hop), 30 patients. Each ratio is the median over the 30 units of
base/candidate L2.

| Row | Rule | Result | Verdict |
|---|---|---|---|
| G10b-R | B6/B10 ≥ 2.0, CI excludes 1, B10 exact on every hop | **18.69×**, CI [18.69, 18.69], 30/30 OK, all exact | **SUPPORTED** |
| G10b-J | B7/B10 ≥ 1.20, CI excludes 1 | **0.84×**, CI [0.84, 0.84] | **NOT_SUPPORTED** |
| G10b-X | 0 class / 0 logit mismatches over all fold-10 windows on the board | **0 / 0** over 2,198 records, 342,888 hops, 274,750 distinct windows (BOARD_MEASURED) | **SUPPORTED** |

The CI has zero width because the unit ratios are heavily tied: 26/30 R ratios and 25/30 J ratios equal their
medians (R spans 18.655-18.693, J 0.8407-0.8419), and all 2,000 bootstrap resamples return those medians.

## All cells (secondary, not decision rows)

Median base/B10 L2 ratio.

| Model | Hop | B6/B10 | B7/B10 |
|---|---|---|---|
| ecg5_flat | 32 (primary) | 18.69 | 0.84 |
| ecg5_flat | 64 | 16.14 | 1.04 |
| ecg5_flat | 128 | 12.54 | 1.30 |
| ecg5_flat | 256 | 8.74 | 1.59 |
| ecg5_gap | 32 | 7.47 | 1.05 |
| ecg5_gap | 64 | 6.56 | 1.08 |
| ecg5_gap | 128 | 5.27 | 1.14 |
| ecg5_gap | 256 | 3.79 | 1.19 |

Geometric means over the 8 cells: B6/B10 8.69, B7/B10 1.14.

Median warm L2 (cycles per hop): flat hop 32 is B10 5,675, B7 4,771, B6 106,080; flat hop 256 is B10 12,186, B7 19,349,
B6 106,448.

Observation (not a decision row): B10's advantage over B7 grows with the hop. Flat B7 scratch traffic rises from
6,088 to 45,960 B/hop between hop 32 and hop 256; B7 takes 904 fewer cycles than B10 at hop 32 and 7,163 more at
hop 256. No isolated per-hop bookkeeping cost was measured, so this is not a causal attribution. The registered primary is hop 32, so G10b-J is NOT_SUPPORTED on ECG. That verdict stands.
Choosing another cell after seeing the data would be a post-hoc change, and the ADR forbids it.

## LAB11 overhead counters (supplementary)

Median bytes per warm hop (the first 3 hops of each unit are excluded), and the peak stack depth.

| Model | Hop | Config | dmem r+w | scratch r+w | imem read | stack peak |
|---|---|---|---|---|---|---|
| flat | 32 | B10 | 22,468 | 0 | 3,668 | 92 |
| flat | 32 | B7 | 16,544 | 6,088 | 3,120 | 88 |
| flat | 32 | B6 | 212,500 | 0 | 63,472 | 104 |
| flat | 256 | B10 | 62,444 | 0 | 9,460 | 88 |
| flat | 256 | B7 | 17,244 | 45,960 | 11,864 | 88 |
| flat | 256 | B6 | 213,360 | 0 | 63,700 | 108 |
| gap | 32 | B10 | 8,492 | 0 | 12,940 | 84 |
| gap | 32 | B7 | 1,716 | 7,112 | 13,600 | 112 |
| gap | 32 | B6 | 204,324 | 0 | 101,044 | 164 |
| gap | 256 | B10 | 51,164 | 0 | 27,296 | 84 |
| gap | 256 | B7 | 5,128 | 46,984 | 30,716 | 112 |
| gap | 256 | B6 | 205,224 | 0 | 101,284 | 168 |

The counters are recorded on a copy of the testbench (`lab11.svh`). The frozen RTL is not changed.

## Accuracy on fold 10 (evaluated once)

The task is ecg5 (NORM, MI, STTC, CD, HYP; single superclass), lead II at 500 Hz. Fold 10 has 11,550 windows. The 95% CI
comes from a patient bootstrap (2,000 draws, seed 20261203).

| Model | FP32 | INT8 | INT8 − FP32 | INT8 95% CI | INT8 macro-F1 |
|---|---|---|---|---|---|
| flat s1 (primary) | 67.68% | 67.67% | −0.01 pp | [65.6, 69.6]% | 0.454 |
| gap s2 | 68.00% | 67.77% | −0.23 pp | [65.7, 69.8]% | 0.469 |

Tune fold, for comparison: 68.69% (flat s1) and 69.01% (gap s2). HYP is almost never predicted (flat: 0 of 392
windows correct), so the macro-F1 is low. The model is constrained to the 2.0 SoC budget (≤ 18,432 B). It is not
enlarged, as the ADR fixed. These numbers describe the model only; they are not a hardware claim.

## Audit

Independent Codex audit (`v2/docs/reviews/G10B_AUDIT.md`, recompute `v2/docs/reviews/g10b_audit/recompute.py`):
all 720 raw hashes verified, every ratio, median, geometric mean, LAB11 value and INT8 metric reproduced; the three
wording findings are fixed above. FP32 accuracy and the patient CI are transcribed from the evidence (not
reconstructable from the INT8 confusion matrices).

## LAB11 speech supplement (supplementary, not frozen)

Owner decision 2026-12-21: 15 cells instead of 90 (90 would take about 100 h). The cells are the first 5 units in G10 run order (speech_test_16, 20, 28, 15, 08) x B6/B7/B10, using the G10 primary kws10_primary_flat model at hop 256. Evidence:
`evidence/runs/g10b_speech_subset_20261221T110007Z_9fcd36c/` (`lab11_summary.json`; raw per-cell JSON in
`data/derived/g10b/speech_supplement_subset/runs`, pinned by `raw_cells.sha256`). All 15 cells are exact on every hop.

| Config | Median L2 | dmem r+w | scratch r+w | imem read | stack peak |
|---|---|---|---|---|---|
| B10 | 17,916 | 35,892 | 73,024 | 12,744 | 92 |
| B7 | 19,556 | 36,212 | 73,200 | 12,292 | 80 |
| B6 | 615,330 | 921,508 | 2,131,288 | 346,136 | 108 |

These are bytes per warm hop (medians). Not a decision row. Median L2 is the median over units of each unit's warm-hop
median. Correction 2026-12-21 (found by the ecosystem LAB11 audit): the first version printed 17,913 for B10. That value
included the 3 warm-up hops, as does `l2_median_of_unit_medians` in the committed `lab11_summary.json`. Excluding them
gives 17,916. B7 and B6 are unchanged. The L2 values come from the counter-instrumented
testbench copy over 5 units. They do not replace the frozen G10 speech results.

Ecosystem independent recompute (ecosystem 841c5c5, `evidence/k5-g10b-audit-20261221T111136Z-1d95988b`, bound to
b52a285): it reproduces all 48 ratios and CIs exactly, with G10b-R SUPPORTED and G10b-J NOT_SUPPORTED. One note: the bootstrap resamples
depend on the unit order. Ordering the units as strings moved one CI endpoint by 3e-6; the registered `ecg_id` order
reproduces the values exactly. Any recompute must use the registered order.

## Status

Owner decision 2026-12-21: **O07 and LAB11 PASS**. The rows are tracked in the ecosystem ACCEPTANCE. Limits: G10b-J is
NOT_SUPPORTED (a registered negative result, in SIM and on the board), energy is not measured (dropped by the owner),
and the speech LAB11 supplement is 15 cells (an owner-decided subset).

## Board (BOARD_MEASURED, 2026-12-21)

Ecosystem ran this on the PYNQ-Z2 through the ADR 0044 relay with the owner's approval. Setup: K4_50 (bit d2ac044e…, fclk0 50.0 MHz),
board tooling 4bf3529. Ecosystem evidence: afc10c7, `evidence/k8-g10b-board-20261221` (receipts tgz c7067edf…) and the
independent audit `evidence/k8-g10b-board-audit-20261221T130748Z-0c4e47f1`, which uses its own PTB-XL rebuild and NumPy
oracle. Hardware-side re-verification: `evidence/runs/g10b_board_verify_*_4bf3529/`.

| Run | Result |
|---|---|
| G10b-X (B10, all fold 10, 11 batches) | 2,198 records, 342,888 hops, 274,750 distinct full windows; 0 class and 0 logit mismatches -> **SUPPORTED** |
| Paired B10 / B7 (30 patients) | 4,680/4,680 hops exact each; board L2 equals frozen SIM L2 on every hop (4,680/4,680 each) |
| Paired B6 | 4,680/4,680 hops exact (L2 host-limited, exactness only) |
| B7/B10 on the board | 0.8407, CI [0.8407, 0.8407] -> G10b-J **NOT_SUPPORTED** on the board too |

The first board run (tooling 3fe49b2) stopped at unit 9, hop 27 with STAT 0x140: the host fed 64 hops ahead at hop 32, and
the 256-word output FIFO overflowed. The tooling was fixed in 4bf3529 to keep at most 21 hops in flight; the peak output
level in run 2 was 235 words. The failed receipts are kept by ecosystem. The board streams are in `data/derived/g10b/board/` (4,396 files; manifest in
the frozen-run evidence directory).

## Not covered here

- The standard RISC-V cores (B0 to B5 of ADR-0037 §4) were not run under this registration. ADR-0040 says why, and what is done instead.
- Energy: dropped from O07 by the owner (2026-12-21). No measured energy is claimed.

