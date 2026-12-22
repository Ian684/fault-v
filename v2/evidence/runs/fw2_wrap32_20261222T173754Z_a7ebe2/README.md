# The 32-bit sample counter of the firmware across 2^32 samples

Reported by the ecosystem session on 2026-12-22, reproduced here on the RTL of the whole SoC (xsim, every hop against the oracle). `v2/verify/soc/wrap32.py`
starts a copy of the firmware 8 hops before the wrap and explains why this equals a real run of 2^32 samples.

| Case | Model | Build | Counter starts at | Proposed fix | Hops right | Sequencer errors |
|---|---|---|---|---|---:|---:|
| fast_from0 | cwru_pilot/model_gap_s2.json | -DFAST_GAP | 0 | no | 24/24 | 0 |
| fast | cwru_pilot/model_gap_s2.json | -DFAST_GAP | 8 hops before 2^32 | no | 7/24 | 0 |
| fast_fixed | cwru_pilot/model_gap_s2.json | -DFAST_GAP | 8 hops before 2^32 | yes | 24/24 | 0 |
| fast_fixed_from0 | cwru_pilot/model_gap_s2.json | -DFAST_GAP | 0 | yes | 24/24 | 0 |
| plain | cwru_pilot/model_gap_s2.json | default | 8 hops before 2^32 | no | 24/24 | 0 |
| flat | speech_pilot/model_flat_s1.json | default | 8 hops before 2^32 | no | 12/12 | 0 |

- **What goes wrong.** With `-DFAST_GAP`, in the hop where `t` returns to 0, `n0 = (t - HOP)/S` is large and `n1 = t/S` is 0, so both loops of the rolling frame sum are
  skipped. The sum keeps the old frames and never gets the new ones: that hop and every later one are wrong until the core restarts
  (this firmware sends EPOCH only at start). No error is raised.
- **When.** After 2^32 samples since the last start: 99.4 h at 12 kHz (the bearing model), 74.6 h at 16 kHz.
- **Who is affected.** Builds with `-DFAST_GAP` (GAP heads), the G7 default for the fault model. Builds without it and the flat speech build are right (last two rows).
- **Strides that are not powers of two** would also give the sequencer a wrong count at the wrap (`t / cums[e]` jumps; it stops with BADCMD). By reading the code, not
  run here: every model in this repository has strides 4,4,2 or 8,4,4 or 8,4,8.
- **Severity: High.** Wrong classes without an error in the default build of the fault model, in its intended use (days without a restart). Not Critical: it needs three to
  four days without a restart, and a restart before that avoids it.
- **Proposed fix**, one line (`fix.patch`), not applied: `v2/runtime/fw2/` is pinned by the ecosystem and the change is the owner's decision. It is right across the wrap and from 0
  (rows 3 and 4).
