# ADR-0038: The firmware's sample counter wraps after 2^32 samples

- **Date:** 2026-12-23
- **Status:** FIXED at 161d78a. The owner approved the fix and the new issue of both target manifests on 2026-12-23 (reply: 套用修正).
- **Severity before the fix:** HIGH. Wrong classes without an error, in the default build of the fault model, in its intended use.
- **Severity of what is left:** MEDIUM, the project's own rating. Two model shapes that no trained model has; see "Known limits".

**Finding.** Reported by the ecosystem session on 2026-12-22 and reproduced here on the RTL of the whole SoC (SIM, `verify/soc/wrap32.py`,
`evidence/runs/fw2_wrap32_20261222T173754Z_a7ebe2/`). `runtime/fw2/fv2_main.c` counts samples in 32 bits. In a `-DFAST_GAP` build the hop in which the counter returns
to 0 had `n0 > n1`, so the rolling frame sum was not updated. That hop and all later ones were wrong until the core restarted: 17 of 17 hops in the run.

**When.** 2^32 samples since the last start: 99.4 h at 12 kHz (bearing model), 74.6 h at 16 kHz.

**Not affected.** Builds without `-DFAST_GAP` and the flat speech build. Every board and benchmark run so far is far shorter.

**Fix.** `n0 = n1 - FV2_ADV` instead of `n0 = (t - FV2_HOP) / FV2_S`. The hop is a whole number of frames, which the compiler checks.

**Evidence, all SIM.**
- `evidence/runs/fw2_regress_20261222T234222Z_d64ca6/` (clean commit 161d78a, `verify/soc/fw2_regress.py`): 42 tests, all as expected. Five trained models are right across the wrap; the old line put
  back is wrong again; the FAST_GAP runs of G7 and G8 are right; 10 of 10 mutants are detected.
- `evidence/runs/fw2_builds_20261222T234808Z_ddccf1/`: 222 builds compared. The 42 builds with `-DFAST_GAP` change, 179 are byte-identical, one links neither before nor after.
- Cost: 102 cycles per hop more in `-DFAST_GAP` builds (34,567 to 34,669 for the bearing model, 0.3 %). The results of G7, G8, G10 and G10b were measured with the firmware before the fix and stay as they are.
- **Not run on the board.** The board receipts in both manifests are from the firmware before the fix.

**Known limits, not covered by the fix.** The compiler accepts both shapes. Every trained model of this project has a total stride of 32, 128 or 256 and 32 or 64 frames, so neither applies to them.
1. `-DFAST_GAP` and a number of frames in the window that is not a power of two: wrong classes without an error after 2^32 samples. The build without `-DFAST_GAP` is right.
   (The first version of this ADR said that both builds are wrong. The simulation shows that this was not correct.)
2. A total stride that is not a power of two: the sequencer stops with an error after 2^32 samples. No wrong class comes out.

**Workaround for both.** Restart the core before 2^32 samples, or for the first one build without `-DFAST_GAP`. After a restart the first `window / hop` results are those of a stream start.
A fix with three more lines, which compile to nothing for every other model, is right for both shapes in four simulations (`general_fix_trial/` in the build comparison). It is not applied: the approval covers the one line.

**Consequence.** No Critical or High correctness bug is open, so E54 can pass on this point. Both manifests now name commit 161d78a. `fv2-pynq-k4_75` therefore also binds two files that changed
since its first issue with earlier decisions of the owner: `spec/abi_v1.md` (one clarifying sentence, ADR-0034) and `tools/fv2c.py` (refuses models the sequencer cannot run; accepted models compile to
the same bytes). The software side has to pin the new commit itself.
