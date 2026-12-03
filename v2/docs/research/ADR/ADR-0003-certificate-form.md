# ADR-0003: Certificate form, hidden-major with incremental pairwise margins
- Date: 2026-12-03 · Status: ACCEPTED as G0 candidate (2 iteration rounds used, per spec §6/§8.1) · Reviewer: pending
- Candidates (all evaluated on 6,608 warm CWRU tune windows, hop 128, evidence g0_pilot_20261203T074141Z_33948b0c):
  - R0/R1 frame-major (process FC1 input frames; bound remaining frames by 127 or per-frame max; class-interval or pairwise test; 3 orders; check every 1/2/4 frames): 24 variants. Certification up to 99.6% but bound cost ~12.6k ops vs 8.3k head MACs -> B9/B7 ~0.6 (slower). REJECTED (cost).
  - Hidden-major (compute hidden units fully, one at a time; box [0,U_j] for the rest), U from {static 127-derived, per-frame max metadata, per-frame sum}, order {index, weight-only W2 influence}, update {naive recompute, incremental}: 12 variants.
- Choice: hidden-major + per-frame-max metadata U + W2-influence order + incremental update (`hm-meta-w2-incr`): cert 100%, 0 mismatches, head MACs 5,242 vs 8,256, bound ops 1,297; B9/B7 = 1.102 (op weight 1), 1.023 (op weight 2).
- Iteration log: round 1 = frame-major -> hidden-major (cert 0% for the top-ranked frame-major variant at hop 512; frame-major variants that certify are too costly); round 2 = naive -> incremental margin update (O(P*H) -> O(P) per step).
- Risks: benefit is near the G0 10% threshold and sensitive to the bound-op cost weight; easy data. A GAP-head model could make the head negligible and remove the motivation (to test on harder data).
- Reversible: yes.
