# ADR-0013: Paderborn secondary-domain models (pre-freeze round)

- **Date:** 2026-12-03
- **Status:** ACCEPTED. Taken under the standing instruction to follow my recommendations.

**First attempt.** The CWRU-style conv stack at 16 kHz overfit. Train loss was about 0, and tune FP32 accuracy was only 44–59% across 6 models.

**Single improvement round.** Two changes, decided on tune only:

- Train-only random gain augmentation in [0.5, 2].
- Early stopping on tune.

Tune FP32 accuracy rose to 72–78%. Every model passed the export check and the native-C check, and INT8 is within 0.9 pp of FP32.

**Selected models** (by tune INT8 accuracy):

| Model | Tune INT8 accuracy |
|---|---|
| flat s1 | 73.7% |
| GAP s3 | 76.7% |

**Limitations (stated honestly):**

- The tune estimate is optimistic. Both early stopping and seed selection used tune.
- Tune has one bearing per class. The inner-race tune bearing KI16 is mostly misclassified (15–19%).
- The test split (6 bearings) is the only unbiased estimate.
