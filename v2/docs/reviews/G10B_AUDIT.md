# Independent G10b ECG audit

Reviewed `v2/benchmarks/g10b/G10B_REPORT.md` at 536dc91 against ADR-0037. **Keep R SUPPORTED, J NOT_SUPPORTED and X open.** The numerical SIM results reproduce. Correct the explanation of the point intervals before publication. Individual ratios differ even though every resampled median was identical.

## Reproduction and scope

From the repository root run `python -I v2/docs/reviews/g10b_audit/recompute.py` with NumPy. The optional argument replaces the default `E:/Codex/Fault_V2_Diamond/data/derived/g10b/frozen/runs`. The script checks the complete filename set and every SHA-256 before parsing any cell, then checks each digest again on consumption. It imports no benchmark code. It compares the independent estimates with the archived summary only after calculation. Exactness here means recorded successful oracle comparisons. Raw logits for an independent oracle replay are unavailable in the cell JSON.

Line numbers below refer to the reviewed report. OK indicates agreement at printed precision or documentary support for a provenance statement. WRONG indicates contradictory evidence. UNSUPPORTED indicates an inference beyond the evidence. Receipt-only checks are explicitly marked.

## Registration, evidence and decisions

| Lines and claim | Status | Independent check or correction |
|---|---|---|
| 1–5, 14, 53, 74, 86 · third domain and evidence boundaries | OK | ADR §§1–6 identify PTB-XL ECG. All 720 timing records are SIM, LAB11 is supplementary, and classification quality describes the model. Although accuracy.json also carries a SIM tag, it provides no RTL timing or board evidence. |
| 9 · stage 1 and stage 2 | OK | Registered 2026-12-20. Frozen registry, order seed 20261209. SIM meta names 2f2a079, whose Git tree acd2117f matches 0353f7b exactly. Registry frozen_at_commit 74b09b1 is the pre-freeze HEAD recorded by freeze_stage2.py. |
| 9–11 · freeze integrity and order | OK | Registry locks equal SIM metadata. Harness hashes including analyze.py and common.py match, as do both model files. Recreating CRLF for registry.json, run_order.json and gate.json reproduces the historical Windows hashes. The LF registry matches accuracy metadata. A direct raw-byte freeze check on the LF checkout would fail. Seeded order mapped through the unit list matches all 720 run.log positions after UTF-8 BOM and whitespace handling. |
| 10 · tune gate | OK | g10b_gate_20261220T143133Z_74b09b1/gate.json covers all 24 registered combinations, each exact with 200/200 and EPOCH at 100. |
| 11 · frozen fold-10 SIM coverage and location | OK | g10b_frozen_20261221T015517Z_2f2a079 and the stated external directory agree. 3 configs × 2 heads × 4 hops × 30 units, 720 hashes matched, 720 OK, zero failures. Stream digests match meta and test manifest. |
| 11 · 354 MB | WRONG | File lengths total 369,721,390 bytes. Replace with 369.72 MB or 352.59 MiB for JSON payloads. |
| 4, 12, 74 · accuracy evaluated once | OK | One recorded evaluation, g10b_test_accuracy_20261221T015848Z_86d6433. Receipt hash matches. models/ptbxl/eval.py checks for an existing receipt before running. This establishes one documented run, with no way to exclude unrecorded runs. |
| 16–17 · primary and units | OK | ADR §§2–3 and frozen primary agree on ecg5_flat s1, hop 32, L2 cycles/hop. make_streams.py selects first eligible ecg_id per patient in ascending order until 30. Manifest has 30 sorted unique record IDs. Patient identities cannot be re-linked from these artifacts alone. |
| 16–17, 30, 55 · statistic | OK | Discard first 3 hops separately per stream. Divide each unit’s median warm baseline L2 by its median warm B10 L2, then take the median across 30 paired units. Paired percentile bootstrap uses 2,000 draws, seed 20261203. |
| 21 · G10b-R | OK | 18.6925110132×, both 95% bounds equal that estimate. 30/30 pairs, B10 exact on 156/156 hops each including cold, 4,680/4,680 total. Clears 2.0, 5% and exclusion of 1. SUPPORTED. |
| 22, 50 · G10b-J | OK | 0.8407048458×, both bounds equal that estimate. 30/30 pairs. CI lies below 1 and does not straddle 1.20. Fails both the gain and 1.20 requirements. NOT_SUPPORTED. |
| 22 · J support rule | OK | The support condition is correct. For completeness add ADR §6’s INDETERMINATE case when the CI straddles 1.20. |
| 4–5, 23, 90–92 · G10b-X | OK | ADR §§3,6 require zero class and zero logit mismatches against the oracle across all fold-10 board windows. Summary says NOT_RUN. No BOARD_MEASURED receipt, so no verdict. Owner approval and ecosystem execution remain necessary. |
| 25–26 · zero width and adequate unit count | OK | Both percentile intervals are points before rounding. All 30 units entered both analyses. |
| 25–26 · identical ratios for all 30 | WRONG | R has 4 distinct ratios spanning 18.655178–18.692511, J has 5 spanning 0.840705–0.841929. Replace with “26/30 R ratios and 25/30 J ratios equal their respective medians. All 2,000 resamples returned those medians.” |
| 25–26 · signal independence as cause | UNSUPPORTED | Each primary configuration has 30 distinct full L2 traces. These observations establish neither independence nor a causal signal effect. Delete the workload-invariance explanation and use the tie counts above. |

## Secondary results and interpretation

Ratios use the paired estimator above. Warm cycles are medians pooled across warm hops, independently checked against all 24 summary tails. Columns include the six cycle counts quoted at lines 45–46.

| Lines and model | Hop | B6/B10 | B7/B10 | Warm B10 / B7 / B6 | Status |
|---|---:|---:|---:|---|---|
| 34, 45 flat primary | 32 | 18.692511 | 0.840705 | 5675 / 4771 / 106080 | OK |
| 35 flat | 64 | 16.141380 | 1.036485 | 6578 / 6818 / 106178 | OK |
| 36 flat | 128 | 12.543309 | 1.303635 | 8480 / 11047 / 106292 | OK |
| 37, 45–46 flat | 256 | 8.735270 | 1.587806 | 12186 / 19349 / 106448 | OK |
| 38 gap | 32 | 7.466494 | 1.048595 | 23130 / 24254 / 172700 | OK |
| 39 gap | 64 | 6.563459 | 1.082713 | 26332 / 28510 / 172829 | OK |
| 40 gap | 128 | 5.272331 | 1.135937 | 32802 / 37261 / 172943 | OK |
| 41 gap | 256 | 3.793369 | 1.194118 | 45632 / 54490 / 173099 | OK |
| 43 geometric means | all 8 | 8.686038 | 1.136214 | Equal weight per unrounded cell median | OK |

| Lines and claim | Status | Independent check or correction |
|---|---|---|
| 28–34, 50–51 · secondary scope and no post-hoc substitution | OK | All eight cells are present. Flat 32 repeats the registered primary. Flat 128 and 256 exceed 1.20 but neither replaces it. ADR §9 precludes result-driven changes. |
| 48–50 · growing B7/B10 and reversal | OK | Both series increase. Flat crosses unity between 32 and 64 and stays above it at 256. Specify flat for the reversal since GAP already exceeds unity at 32. |
| 48–50 · new scratch data costs less than bookkeeping | UNSUPPORTED | Traffic includes repeated reads and writes. No isolated bookkeeping cost is measured. Replace with “Flat B7 scratch traffic rises from 6,088 to 45,960 B/hop. B7 takes 904 fewer cycles than B10 at 32 and 7,163 more at 256.” |

## LAB11

Lines 53–58 are **OK**. For each warm hop sum reads and writes within each data region before taking medians. Use instruction reads only and maximum warm stack peak. The 12 displayed rows cover both endpoint hops. None enters the verdicts.

| Line and cell | dmem | scratch | imem | Stack | Status |
|---|---:|---:|---:|---:|---|
| 59 flat 32 B10 | 22468 | 0 | 3668 | 92 | OK |
| 60 flat 32 B7 | 16544 | 6088 | 3120 | 88 | OK |
| 61 flat 32 B6 | 212500 | 0 | 63472 | 104 | OK |
| 62 flat 256 B10 | 62444 | 0 | 9460 | 88 | OK |
| 63 flat 256 B7 | 17244 | 45960 | 11864 | 88 | OK |
| 64 flat 256 B6 | 213360 | 0 | 63700 | 108 | OK |
| 65 gap 32 B10 | 8492 | 0 | 12940 | 84 | OK |
| 66 gap 32 B7 | 1716 | 7112 | 13600 | 112 | OK |
| 67 gap 32 B6 | 204324 | 0 | 101044 | 164 | OK |
| 68 gap 256 B10 | 51164 | 0 | 27296 | 84 | OK |
| 69 gap 256 B7 | 5128 | 46984 | 30716 | 112 | OK |
| 70 gap 256 B6 | 205224 | 0 | 101284 | 168 | OK |

Line 72 is **OK**. The instrument function in runner.py inserts lab11.svh into a private tb_lab.sv. The locked RTL tree e864f83b matches the run commit.

## Accuracy and remaining scope

Only INT8 confusion matrices are supplied. Rows are true labels and columns are predictions per scripts/pu_eval.py. Accuracy is trace divided by total. Macro-F1 averages twice the diagonal divided by row plus column totals over five classes. FP32 and CI entries below are **OK as transcriptions only**. Neither FP32 predictions nor patient-level correct and total counts survive in the matrices. A window bootstrap would estimate a different interval.

| Lines and claim | Status | Independent check or correction |
|---|---|---|
| 76 · task and count | OK | ADR §2 and models/ptbxl/data.py agree on single-superclass NORM, MI, STTC, CD, HYP, lead II, 500 Hz. Both matrices total 11,550 windows for the ecg5 subset, 1,650 records and 1,481 patients per receipt. This is distinct from board coverage. |
| 76–77 · patient 95% CI method | OK | eval.py seeds each model with 20261203. pu_eval.py resamples patient groups 2,000 times, pools their windows and takes percentiles 2.5 and 97.5. Receipt agrees. |
| 81 · primary flat s1 | OK | INT8 7816/11550 = 67.670996%, macro-F1 0.453860. Receipt FP32 67.679654% gives −0.008658 pp. Recorded CI [65.606657, 69.639640]%. |
| 82 · gap s2 | OK | INT8 7827/11550 = 67.766234%, macro-F1 0.469392. Receipt FP32 68.000000% gives −0.233766 pp. Recorded CI [65.703459, 69.831804]%. |
| 84 · tune comparison | OK | ADR §2 and ptbxl_ecg5_tune_eval.log agree on INT8 flat s1 68.688367% and gap s2 69.011258%. |
| 84–85 · rare HYP predictions and low macro-F1 | OK | Each predicts HYP 11 times in 11,550. Flat gets 0/392 and GAP 8/392 correct. HYP contributes F1 of 0 and 16/403 respectively, depressing the equal-class average. |
| 85–86 · fixed 2.0 budget and model identity | OK | Maximum recorded model_total 17,656 B versus 18,432 B capacity. Both selected files match frozen hashes and accuracy metadata. |
| 90–92 · prepared board streams and approximate scale | OK | board_streams_manifest.json lists 2,198 distinct records × 2 models = 4,396 paths. ADR §3 estimate of 124 windows per record gives 272,552. This checks manifest coverage and a planning estimate only. The board must report the actual window convention and count. |
| 93 · energy | OK | ADR introduction defers instrumentation to the owner. No energy result appears in this evidence. |
| 94 · speech | OK | Conditional pointer only. ADR §5 and the harness README classify the separate speech rerun as supplementary and unfrozen. No speech result is claimed. |

## Registration gaps outside the decision rows

- ADR §4 calls for capacity handling for B0–B5. The README explicitly excludes that study. Document the missing dispositions before claiming complete registration coverage. The 720 count covers the frozen B6/B7/B10 grid only. (Answered on 2026-12-23 by ADR-0040.)
- ADR §3 estimates about 124 hops at 32. SIM checks 156 including startup, with 153 warm. Warm counts at 64, 128 and 256 are 75, 36 and 16. Flag the last two as below the cited 40-warm-hop reference. They remain descriptive. Do not extrapolate board coverage from SIM checks.
- Link the confusion matrices in accuracy.json and per-job L1 records in raw LAB11 for ADR §§2,5. Identify the pending paired primary board runs under §8 separately from X. The harness README contains the PTB-XL attribution required by §1.

## Overall recommendation

**Revise the report while retaining the registered verdicts.** Correct the size and CI explanation, remove the unsupported cost attribution, and state the limits of the secondary and board evidence. No timing rerun or change of primary cell is warranted.
