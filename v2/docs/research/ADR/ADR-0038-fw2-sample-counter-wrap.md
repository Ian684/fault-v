# ADR-0038: The firmware's sample counter wraps after 2^32 samples

- **Date:** 2026-12-23
- **Status:** FIXED by two changes, 161d78a and adf656b. The owner approved each of them, with a new issue of both target manifests, on 2026-12-23 (replies: 套用修正, 套用).
- **Severity before the first change:** HIGH. Wrong classes without an error, in the default build of the fault model, in its intended use.
- **Severity between the two changes:** MEDIUM, the project's own rating. Two model shapes that no trained model has.
- **What is left:** no known limit of the running time. The fixed firmware has also run on the board, on both targets and past 2^32 samples (last section).

**Finding.** Reported by the ecosystem session on 2026-12-22 and reproduced here on the RTL of the whole SoC (SIM, `verify/soc/wrap32.py`,
`evidence/runs/fw2_wrap32_20261222T173754Z_a7ebe2/`). `runtime/fw2/fv2_main.c` counts samples in 32 bits. In a `-DFAST_GAP` build the hop in which the counter returns
to 0 had `n0 > n1`, so the rolling frame sum was not updated. That hop and all later ones were wrong until the core restarted: 17 of 17 hops in the run.

**When.** 2^32 samples since the last start: 99.4 h at 12 kHz (bearing model), 74.6 h at 16 kHz.

**Not affected by this.** Builds without `-DFAST_GAP` and the flat speech build. Every board and benchmark run so far is far shorter.

**First change (161d78a).** `n0 = n1 - FV2_ADV` instead of `n0 = (t - FV2_HOP) / FV2_S`. The hop is a whole number of frames, which the compiler checks.

**Evidence for the first change, all SIM.**
- `evidence/runs/fw2_regress_20261222T234222Z_d64ca6/` (clean commit 161d78a, `verify/soc/fw2_regress.py`): 42 tests, all as expected. Five trained models are right across the wrap; the old line put
  back is wrong again; the FAST_GAP runs of G7 and G8 are right; 10 of 10 mutants are detected.
- `evidence/runs/fw2_builds_20261222T234808Z_ddccf1/`: 222 builds compared. The 42 builds with `-DFAST_GAP` change, 179 are byte-identical, one links neither before nor after.
- Cost: 102 cycles per hop more in `-DFAST_GAP` builds (34,567 to 34,669 for the bearing model, 0.3 %). The results of G7, G8, G10 and G10b were measured with the firmware before the fix and stay as they are.
- Not run on the board at that time; done later the same day, see the last section. The board receipts in both manifests are from the firmware before the fix.

**What the first change left open.** Two model shapes that the compiler accepts. Every trained model of this project has a total stride of 32, 128 or 256 and 32 or 64 frames, so neither applies to them.
1. `-DFAST_GAP` and a number of frames in the window that is not a power of two: wrong classes without an error after 2^32 samples. The build without `-DFAST_GAP` was right.
2. A total stride that is not a power of two: the sequencer stopped with an error after 2^32 samples. No wrong class came out.

**Second change (adf656b).** For these shapes the firmware takes 65,536 frames out of `t` as soon as `t` holds 131,072 frames, and adds them up in `fo`, modulo 65,536 times the number of frames. The sequencer takes
counts modulo 2^16, so it does not see the difference; the slots of the head ring come from `t` and `fo` together. The lines compile to nothing when both numbers are powers of two.
No sum can overflow for a model that the compiler accepts: a hop is below 16,384 samples, so the total stride is too, and the head ring holds fewer than 16,384 frames.

**These are not the lines of the trial.** The owner was asked about, and approved, "three more lines" with this purpose, meaning those tried first (`general_fix_trial/` in the first build comparison). They overflow for windows
of 32,768 samples or more: a model with a window of 33,600 samples would have failed after 109 million samples (2.5 h at 12 kHz) instead of 2^32. The question to the owner did not say so. Before anything was applied, other
lines with the same purpose were written; the report to the owner of the same day names the difference. Do not use the lines of the trial.

**Evidence for the second change, all SIM.**
- `evidence/runs/fw2_regress_20261223T033521Z_246b4a/` (clean commit adf656b): 49 tests, all as expected.
- `verify/soc/fw2_long.py`, part of that run: the firmware source, compiled for a PC with a model of the sequencer, over the start, one whole period of its counters and the points where they go back. 18 settings are right: six
  trained models and seven shapes that are not powers of two, with windows from 60 to 72,000 samples. Four controls are found, among them the line before the first change and the lines of the trial.
- `evidence/runs/fw2_shapes_20261223T034829Z_7c8753/` (`verify/soc/fw2_shapes.py`): the same test for 284 random shapes that the compiler accepts, each over one whole period of its counters, all right. With the lines of the trial 23 of them are
  wrong, all with windows of 32,768 samples or more.
- `verify/soc/wrap32.py`, part of the regression: the RTL of the whole SoC around those points. The two controls without the new lines fail as described above.
- `evidence/runs/fw2_builds_20261223T033505Z_5c1e0a/`: 222 builds compared. 221 are byte-identical to those of the first change, one links neither before nor after. No firmware image of a trained model changes, so the second change costs them nothing.
- Not run on the board at that time, see the last section.

**Consequence.** No Critical or High correctness bug is open, so E54 can pass on this point, and no restart is needed for any accepted model. Both manifests now name commit adf656b. `fv2-pynq-k4_75` therefore also binds two files that changed
since its first issue with earlier decisions of the owner: `spec/abi_v1.md` (one clarifying sentence, ADR-0034) and `tools/fv2c.py` (refuses models the sequencer cannot run; accepted models compile to
the same bytes). The software side has to pin the new commit itself.

**Board run (2026-12-23, BOARD_MEASURED).** `evidence/runs/fw2_board_20261223T082339Z_8195cc/`, program in `verify/fw2_board/`. The owner approved the session. Both targets with their approved bitstreams: fv2-pynq-k4_75 at 76.9 MHz and
fv2-pynq-h2t-k4_62 at 62.5 MHz. On each of them 33 of 33 jobs ended as expected.
- The 23 cases of `wrap32.py`, with the images and streams of the RTL simulation: every output word is equal to the RTL's, and so are the cycles of every hop. The three controls with old lines fail in the same way as there.
- From a normal start, three shapes that are not powers of two ran through a whole period of their counters (54.7, 107.1 and 415.4 million samples), and one with a window of 33,600 samples ran for 115.2 million. All outputs are right.
  The lines of the trial stop the sequencer at hop 113,595. `fw2_long.py` had predicted this hop.
- A trained speech model with the unmodified firmware ran 4,296,007,680 samples in one stream, so past 2^32: all 4,195,320 hops are right. It took 53 minutes on K4 and 65 on H2T.
- The first change costs 102 cycles per hop here too (35,645 to 35,747 for the bearing model).
- Judged by `reference/oracle.py`: a CRC per block of 4,096 hops, the CRC-32 that the PL counts over all words, and the words themselves around every point where a counter goes back.
- Limits: the inputs are random samples that repeat after 1,009 hops (211 for the long window), and the stream runs as fast as the core takes it, not at the rate of a sensor. The shapes that are not powers of two carry the weights of trained models but were
  not trained in that shape. The manifests were not issued again, because hardware, bitstream and firmware did not change.
