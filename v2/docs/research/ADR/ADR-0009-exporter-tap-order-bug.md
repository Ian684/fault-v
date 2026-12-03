# ADR-0009: Exporter bug — conv kernel taps reversed (found in G1, 2026-12-03)

- Date: 2026-12-03 · Status: FIXED · Severity: HIGH (accuracy numbers), none for exactness/cost · Reviewer: pending

## Symptom
Speech INT8 accuracy 47.1% vs FP32 62.0% on identical per-clip inputs; QAT fake-quant reached 64% but the integer
pipeline stayed at 48-50%, so the loss was not quantization.

## Root cause
The numeric contract (v2/spec/numeric_contract.md §1), the oracle and the streaming engine define
`acc[n] = b + Σ_i w[i]·in[n·s + s − 1 − i]` (tap 0 = newest input). PyTorch `conv1d` is cross-correlation
(tap 0 = oldest input of the window). `train.py` exported the torch weights without reversing the taps. Oracle and
engine shared the same (reversed) convention, so every exactness check passed while the deployed integer model was a
*different* model (time-reversed kernels) from the one trained.

Localisation: element-wise float-vs-integer comparison per layer with identical inputs (layer 0 already off on 8.7% of
elements by > 1 LSB, max 64).

## Fix
`train.py` exporter reverses conv taps (`wq[:, :, ::-1]`); contract unchanged; model JSON records
`exporter="v1-taps-reversed (ADR-0009)"`. Check on speech flat s3 (re-export from the same FP32 weights, no retraining):
INT8 per-clip 62.33% vs FP32 62.03%.

## Impact (what must be re-run; nothing deleted)
- NOT affected: exactness evidence (oracle vs engine, certificate soundness, RTL), op counts, cost models, feed RTL.
- AFFECTED: every INT8 accuracy number in G0 (CWRU fault9, Speech kws10, CWRU4 was 100% either way), the
  GAP-vs-flat INT8 comparison, and certification rates / B9 costs (they depend on the deployed model's margins).
- Action: all 12 fault9/speech models re-exported from their saved FP32 weights into `*_v1/`; G0 harder-data and
  speech evaluations re-run on the corrected models; ADR-0006/0007 annotated with the corrected numbers.

## Prevention (new required check, E08)
Export consistency test: for every exported model, run the torch model and the integer engine on the same inputs and
require per-layer agreement within quantization error (|float/s − int| ≤ 1 LSB for >= 99% of elements) before any
accuracy is reported. Oracle-vs-engine equality alone cannot detect a contract mismatch with the trainer.
