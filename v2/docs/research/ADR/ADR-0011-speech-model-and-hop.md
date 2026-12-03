# ADR-0011: Speech primary model and hop (pre-freeze change to ADR-0010)

- **Date:** 2026-12-03
- **Status:** ACCEPTED. Made under the human's standing instruction to follow my recommendations.
- **Reviewer:** pending.
- **Scope:** pre-freeze. Test is still sealed.

## Evidence

One search round, seed 1, FP32 accuracy on the tune split, 3,000 training clips per class.

Log: `tmp/speech_search.log`. Models: `models/speech_pilot/search/`.

| Config | int8 weight bytes | Total stride S | Tune accuracy |
|---|---|---|---|
| speech_a flat, shift augmentation 1000 | 10,528 | 128 | 0.590 |
| **speech_c flat, no augmentation** | 15,008 | 256 | **0.684** |
| speech_c flat, shift augmentation 1000 | 15,008 | 256 | 0.668 |
| speech_d flat, shift augmentation 1000 | 17,056 | 256 | 0.733 |
| speech_c GAP, shift augmentation 1000 | 7,072 | 256 | 0.617 |

## Hard constraints

1. **Data budget.** DMEM plus scratch is 20,480 B, and must hold weights, biases, rings, tags, input history and stack.
   - speech_d needs 17,416 B for weights and biases alone.
   - Rings, input and a 1 KiB stack add about 3 KB more.
   - speech_d is therefore **excluded**. No size-trimmed variant is tried, because that would be a second search round.
2. **Stride and hop.** The hop must be a multiple of S, otherwise there is no stride-phase reuse (numeric contract §1).
   - S = 256 rules out the 128-sample (16 ms) hop recorded in ADR-0010.

## Decision

- **Primary model:** speech_c, flat head, no augmentation.
  - Train 3 seeds; pick the seed using tune only; report all three seeds.
  - Also train speech_c with a GAP head (no augmentation) for the second-topology instance.
- **Primary hop:** 256 samples = **32 ms**.
  - This is one new last-layer frame per hop, which is the finest granularity this model allows.
  - It sits in the commonly used 20–40 ms range for streaming keyword-spotting updates.
- **Hop sweep:** 256, 512, 1024 and 2048 samples, i.e. 1, 2, 4 and 8 new frames per hop. All four are reported.
- **Comparison with ADR-0010:** hop changes from 16 ms to 32 ms and the model from speech_a to speech_c. The reason is the measured accuracy gain within the fixed budget (+9 pp over the best speech_a configuration). Nothing else changes.

## Risk

A 32 ms update is coarser than 16 ms. The latency claim in the report must say 32 ms.
