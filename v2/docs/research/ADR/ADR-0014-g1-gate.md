# ADR-0014: G1 gate — PASS WITH DOCUMENTED SHORTFALLS

- **Date:** 2026-12-03
- **Status:** ACCEPTED. Decided under the standing instruction to follow my recommendations.

## What G1 delivered (all evidence in `evidence/g1/`)

- **Data (E06).** Speech Commands (CC BY 4.0) is the primary dataset. Paderborn (CC BY-NC 4.0) is the formal secondary dataset; the human confirmed that use in the competition is acceptable. CWRU is used for pilots only. Leakage check over all three datasets: 0 group overlap.
- **Models and test (E07).** 4 frozen instances, 2 topologies, 2 domains.
  - Test was evaluated exactly once per domain, after a freeze commit (`120ffe9`, `5d4b261`).
  - Speech: flat 65.7% INT8 (95% CI 62.3–68.8); GAP 64.7%.
  - Paderborn: flat 54.5% (95% CI 21.8–83.3); GAP 46.5%.
- **Reference implementations (E08, E09).**
  - Independent oracle: export consistency 20/20 models.
  - Native C: bit-exact on 20/20 models.
  - Exporter bug found and fixed (ADR-0009).
- **Baselines (E10, E33).**
  - The 1.0 regressions reproduce cycle-identically (744 runs).
  - B1/B6/B7-SW measured on 1.0 RTL. B4 measured on PicoRV32. B0 timed out (recorded).

## Shortfalls (kept; thresholds not lowered)

1. **Speech primary flat misses the INT8 target.** INT8 is 3.5 pp below FP32 on test (target ≤ 2 pp; tune showed 1.6 pp). It is not re-tuned now: the decision would be informed by test. Any fix (e.g. QAT of the primary model) requires a new ADR and a re-freeze, with this result kept.
2. **Paderborn cross-bearing generalization is weak.** Test accuracy is 46–55% (3 classes), with wide CIs because there are only 6 test bearings. Tune overestimated by about 20 pp (early stopping and seed selection both used tune, and tune has one bearing per class). Domain generalization is therefore NOT claimed. The secondary domain still serves its system role: exactness, INT8 parity and cost on a second signal type.
3. **B3 (same CPU with Zmmul) is not yet run.** This is G3 work. **E08 overflow/tie goldens are incomplete.**

## Why proceed

Alt-1's claims concern hardware:

- streaming exactness against the frozen INT8 model,
- feed utilization,
- latency/PPA against strong baselines on the same frozen models and inputs.

None of these depends on the absolute accuracy of the models. The frozen models and data define the benchmark. G2 (performance counters, memory/feed) can start.

## Risks

- Reviewers will question the modest accuracy. The report must state accuracy as a model property, kept separate from the hardware claims.
