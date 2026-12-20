# ADR-0037: G10b registration, third domain (PTB-XL ECG) and overhead counters (registered 2026-12-20)

- **Date:** 2026-12-20
- **Status:** REGISTERED (stage 1 of 2), approved by the owner 2026-12-20, before any G10b timing run and before
  fold 10 was opened. Stage 2 (`benchmarks/g10b/registry.json` -> `frozen: true`) follows the tune-fold exactness gate.
  The title's "DRAFT" refers to its history; the sections below are binding from this commit.
- **Why:** owner decision 2026-12-20. O07 scope is a third domain with ≥ 30 test units (statistical power for LAB04),
  the overhead records that G10 registered but never collected (LAB11, G10_REPORT §7.3), and ≥ 100,000 distinct real
  windows. The fourth dataset, an extra external core and 100 MHz are not done (low value for the claims; 100 MHz needs
  RTL changes). Energy measurement waits for the owner's instrument decision.
- **Relation to G10:** G10 (ADR-0024, ADR-0028, frozen e2cd0de) is kept unchanged and no G10 verdict changes. G10b is a
  separate, new registration. It reuses ADR-0024's boundaries (§5), statistics (§6) and exactness gate (§4) unless this
  ADR says otherwise.

## 1. Dataset

- **PTB-XL 1.0.3** (PhysioNet, CC BY 4.0, open access; DOI 10.13026/kfzx-aw45). 21,799 twelve-lead ECG records from
  18,869 patients, 10 s each, 500 Hz (16-bit, 1 µV/LSB), plus a 100 Hz copy. ZIP 1.7 GB, 3.0 GB uncompressed.
- Attribution required (CC BY 4.0): Wagner et al., PTB-XL, Scientific Data 2020, and the PhysioNet citation.
- Stored under `../data/ptbxl/` (outside git), treated as untrusted input: read only by our own scripts with `python -I`.
- **Split:** the dataset's own patient-grouped `strat_fold`. Folds 1-8 train, fold 9 tune (model selection and all
  development), fold 10 test. Fold 10 is sealed in code, as CWRU load 3 was, until stage 2 is frozen.

## 2. Task and model (fixed on the tune fold only, then frozen at stage 2)

- Input: one lead (II), 500 Hz, the same INT8 Conv1D streaming model family as speech and Paderborn (`tools/fv2c.py`):
  the G1 trainer's default CWRU-style stack (3 causal convs, total stride 32, T = 32 frames), trained through
  `models/ptbxl/train.py`, which loads the frozen G1 trainer unchanged and swaps in `models/ptbxl/data.py`.
  Candidates: flat and GAP heads, seeds 1-3, picked on the tune fold only (as G1 did). First compile check: flat s1
  uses 10,872 B of 18,432 B at hop 32.
- **Tune-only selection (2026-12-20, `evidence/runs/g10b_tune_select_20261220T120221Z_ab1cdde/`):** six candidates,
  tune-fold INT8 accuracy (runtime stream engine) 68.2-69.0%, INT8 minus FP32 between -0.35 and +0.04 pp, macro-F1
  0.46-0.48 (the classes are imbalanced, NORM is 56% of records, and HYP is rarely recognised). Selected:
  **ecg5_flat = `models/ptbxl/ecg5/model_flat_s1.json`** (primary, 68.69%) and **ecg5_gap =
  `models/ptbxl/ecg5/model_gap_s2.json`** (69.01%). The unselected four stay in the repo. Fold 10 was not opened.
- Task: the five diagnostic superclasses (NORM, MI, STTC, CD, HYP), records with exactly one superclass. If that leaves
  too few training records, fall back to NORM vs abnormal (binary), decided on train/tune counts before stage 2.
- Capacity: the model must fit the existing 2.0 SoC budget (model ≤ 18,432 B, the G10 limit). It is not enlarged; a
  model that does not fit is shrunk, and accuracy is whatever results.
- Accuracy is reported as a model property (FP32, INT8, macro-F1, confusion matrix, 95% CI by patient bootstrap),
  evaluated once on fold 10, as ADR-0014 did for G1.

## 3. Streams and units

- **Unit:** one test patient (one record in fold 10; for a patient with several records in fold 10, the first by
  `ecg_id`). Units are drawn from fold 10 in `ecg_id` order, the first 30 usable records (file order, not chosen by
  result).
- **Stream:** the 10 s record streamed sample by sample. The model window is 1,024 samples (2.05 s; receptive field
  window + 68), so one record gives about 124 hops at hop 32 (≥ 40 warm hops, the ADR-0024 minimum).
- **Hops:** 32 (primary), 64, 128, 256 samples at 500 Hz (64-512 ms). The primary hop is fixed here, before any timing.
  (The first draft listed hop 16; fv2c rejects it because a hop must be a multiple of the total stride 32. Found on the
  tune-only compile check 2026-12-20, before any timing run.)
- **100,000 windows (BOARD_MEASURED):** a separate exactness-only run over all of fold 10 (about 2,200 records), B10
  on the PYNQ-Z2 (active K4 target, no new bitstream) against the oracle, every hop, no timing claim. At hop 32 this is
  about 272,000 distinct windows. It runs on the board because RTL SIM of that many hops would take on the order of
  100 hours. Run by the ecosystem session with the owner's approval; the receipt and the oracle comparison come back to
  this repo as evidence.

## 4. Configurations

B6, B7, B10 on the 2.0 SoC as defined in ADR-0024/0025 (the same RTL and K4 build as G10; only the firmware variant differs).
B0-B5 are run on ECG cells only if the model fits their capacity; otherwise `REJECTED_CAPACITY`, as in G10. B8/B9
(certificate) are not run: R02 is already NOT_SUPPORTED and the certificate is not part of O07.

## 5. Overhead counters (LAB11; supplementary to G10)

On the same frozen ECG runs and on a supplementary, non-frozen rerun of the G10 primary speech cell (B6, B7, B10):
L1 per kernel/job, bytes read and written per memory region, and stack high-water mark by stack painting. Collected
with firmware/testbench counters added for this purpose. They are reported as measurements; they cannot change any
G10 or G10b verdict.

## 6. Decision rules (pre-registered)

| Row | Supported if | Otherwise |
|---|---|---|
| G10b-R / H-R on ECG | B6/B10 L2 ≥ 2.0 on the primary ECG cell, CI excluding 1, B10 exact on every hop | not supported |
| G10b-J / H-J2 on ECG | B7/B10 L2 ≥ 1.20 on the primary ECG cell, CI excluding 1 | not supported; CI straddling 1.20 is indeterminate |
| G10b-X / exactness at scale (BOARD_MEASURED) | 0 class and 0 logit mismatches against the oracle over all fold-10 windows on the board | not supported |

Statistics as ADR-0024 §6 (30 units, 3 warm-up hops, per-unit median, paired bootstrap 2,000 draws, seed 20261203;
"improvement" needs a CI excluding 1 and ≥ 5%). The analysis script is hash-locked in the registry at stage 2.

## 7. Two-stage freeze

1. **Stage 1:** this ADR, after owner approval (status becomes REGISTERED).
2. **Stage 2:** dataset hashes, model hashes, firmware and tool hashes, analysis script hash, run order, recorded in
   `benchmarks/g10b/registry.json` after the exactness gate passes on the tune fold. Only then is fold 10 opened.

## 8. Board

Paired board runs (B7, B10, and B6 for exactness) of the primary ECG cell are done by the ecosystem session on the
PYNQ-Z2 with the owner's approval each time, using the active K4 target. No new bitstream is needed.

## 9. What would change this registration

Only a new ADR that keeps this one, for a configuration that cannot be built as defined or a tool failure. Results never
change it.
