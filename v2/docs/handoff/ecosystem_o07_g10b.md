# O07 / G10b: what is left for fault-v-ecosystem (2026-12-21)

Hardware-side work is done. Every board run below needs the owner's approval each time (board rule).

## Done on the hardware side (SIM / model property)

| Item | Result | Commit / evidence |
|---|---|---|
| Registration | ADR-0037 registered (stage 1); stage-2 freeze | 6a7c537, 0353f7b (`benchmarks/g10b/registry.json`, frozen true) |
| Exactness gate, tune fold | 24/24 cells exact | `evidence/runs/g10b_gate_20261220T143133Z_74b09b1/` |
| Frozen SIM, fold 10, 30 patients | 720/720 OK; **G10b-R SUPPORTED** (B6/B10 18.69x); **G10b-J NOT_SUPPORTED** (B7/B10 0.84x at the registered primary hop 32) | 45d8032, `evidence/runs/g10b_frozen_20261221T015517Z_2f2a079/` |
| Fold-10 accuracy, evaluated once | flat s1 INT8 67.68% [65.6, 69.6], gap s2 67.77% | 1832054, `evidence/runs/g10b_test_accuracy_20261221T015848Z_86d6433/` |
| LAB11 overhead counters | ECG 720 cells; speech supplement 15/15 | `G10B_REPORT.md`, ddbc17e |
| Independent audit (Codex) | all numbers reproduce from raw; 3 wording fixes applied | 47580a7, cba69ba (`docs/reviews/G10B_AUDIT.md`) |

Report: `v2/benchmarks/g10b/G10B_REPORT.md`.

## Dropped (owner 2026-12-21)

- Energy measurement: no instrument will be bought. No measured energy is claimed. Any energy figure stays ASIC_ESTIMATED.
- Already out of scope since the registration: a fourth dataset, an extra external core, and 100 MHz.

## Left for ecosystem

1. **G10b-X, exactness at scale (BOARD_MEASURED), the only open O07 row.**
   - Run: B10 on the PYNQ-Z2, active K4 target, no new bitstream.
   - Workload: primary model `models/ptbxl/ecg5/model_flat_s1.json`, hop 32, every record of fold 10 (2,198 records,
     about 272,000 distinct windows). Compare every hop against `v2/reference/oracle.py`.
   - Pass: 0 class mismatches and 0 logit mismatches over all windows. No timing claim.
   - Streams: `E:/Codex/Fault_V2_Diamond/data/derived/g10b/board/ecg5_flat/<ecg_id>.npy` on this machine. Their hashes
     are committed in `evidence/runs/g10b_frozen_20261221T015517Z_2f2a079/board_streams_manifest.json`. To regenerate
     them independently, download PTB-XL 1.0.3 (zip sha256 2d98687a…aec29812) and run
     `python -I v2/benchmarks/g10b/make_streams.py board`; the output must match the manifest byte for byte.
   - Return to this repo: the receipt (commit, bitstream and firmware hashes, stream manifest hash, number of records
     and windows, mismatch counts, raw log with sha256). It becomes the G10b-X evidence.
2. **Paired board timing of the primary ECG cell (ADR-0037 §8):** B7 and B10 (and B6 for exactness) on the board,
   flat s1, hop 32, the same 30 fold-10 patients as the SIM run (`data/derived/g10b/test/`, manifest in the same
   evidence directory). BOARD_MEASURED, reported next to the SIM ratio, never mixed with it.
3. **Independent recompute (ecosystem habit):** recompute G10b-R/J and accuracy from the raw files. The raw per-cell JSON is in
   `data/derived/g10b/frozen/runs/` (pinned by `raw_cells.sha256`). `docs/reviews/g10b_audit/recompute.py` is one
   recompute, but ecosystem may use its own.

No pinned hardware path changed for O07: v2/rtl, firmware and ABI are as at the K4 target. `v2/models/ptbxl/` is new
(model files and eval script).
