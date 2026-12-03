# ADR-0002: G0 pilot dataset and grouping
- Date: 2026-12-03 · Status: ACCEPTED for G0 only (G1 re-decides; human approval needed for the frozen primary) · Reviewer: pending
- Problem: G0 needs real data with leakage-safe grouping before any model choice.
- Choice: CWRU Bearing Data Center, 12 kHz drive-end files for normal / IR007 / B007 / OR007@6 at loads 0-3 HP (16 files, SHA256SUMS in data dir). Group = recording; split by load: train {0,1}, tune {2}, test {3}. The test split is sealed in code (`data.recordings('test')` raises) and was never read in G0.
- Known limitations (must be resolved at G1):
  1. One recording per class per load: grouping by load gives only 2 train recordings/class.
  2. The normal-baseline files may be recorded at a different sample rate than the 12 kHz fault files (to verify from the CWRU site); classifiers can exploit this. Not corrected in the pilot.
  3. 0.007in faults are trivially separable (FP32 and INT8 tune accuracy 100%), which inflates certification rates. G0 conclusions on H-C/H-J are therefore optimistic.
- Next: second-domain or harder pilot (Paderborn cross-condition or Speech Commands with speaker split) before GO.
