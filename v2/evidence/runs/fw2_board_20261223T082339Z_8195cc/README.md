# Board run of the fixed firmware (ADR-0038)

**PASS, BOARD_MEASURED (PYNQ-Z2, 2026-12-23).** The firmware of commit `adf656b` ran on both approved board targets. 33 of 33 jobs on each target ended as expected. What the sessions are and how to repeat them: `verify/fw2_board/README.md`.

| Session | Target, clock | Jobs as expected | Hops that had to be right, all right | Samples in them | Time on the board |
|---|---|---|---|---|---|
| `k4_sim` | fv2-pynq-k4_75, 76.9 MHz | 23 of 23 | 806 | 226,560 | 1 s |
| `k4_free` | fv2-pynq-k4_75, 76.9 MHz | 9 of 9 | 3,468,820 | 720,605,696 | 1,473 s |
| `k4_long` | fv2-pynq-k4_75, 76.9 MHz | 1 of 1 | 4,195,320 | 4,296,007,680 | 3,180 s |
| `h2t_sim` | fv2-pynq-h2t-k4_62, 62.5 MHz | 23 of 23 | 806 | 226,560 | 2 s |
| `h2t_free` | fv2-pynq-h2t-k4_62, 62.5 MHz | 9 of 9 | 3,468,820 | 720,605,696 | 1,813 s |
| `h2t_long` | fv2-pynq-h2t-k4_62, 62.5 MHz | 1 of 1 | 4,195,320 | 4,296,007,680 | 3,912 s |

**What ran**

- `sim`: the 23 cases of `verify/soc/wrap32.py` with the images and streams of the RTL simulation. Every output word and the cycles of every hop are equal to the RTL's.
- `free`, from a normal start:

| Job | Hops | Samples | Cycles per hop | K4 | H2T |
|---|---|---|---|---|---|
| `f9_default` | 60,000 | 7,680,000 | 35,747 | right | right |
| `f9_before` | 60,000 | 7,680,000 | 35,645 | right | right |
| `t24_period` | 426,996 | 54,655,488 | 43,215 | right | right |
| `s48_period` | 558,072 | 107,149,824 | 39,267 | right | right |
| `flat96_period` | 2,163,752 | 415,440,384 | 13,677 | right | right |
| `t24_plain_run` | 40,000 | 5,120,000 | 88,342 | right | right |
| `s48_plain_run` | 40,000 | 7,680,000 | 82,803 | right | right |
| `long_shape` | 120,000 | 115,200,000 | 138,219 | right | right |
| `long_trial` | 120,000 | 109,054,464 | 138,072 | stops at hop 113,595, as predicted | stops at hop 113,595, as predicted |
| `kws1_2p32` | 4,195,320 | 4,296,007,680 | 58,238 | right | right |

`f9_*` is the bearing model, `kws1_2p32` a speech model; both are trained. `*_period` ran through a whole period of the counters. `long_*` has a window of 33,600 samples. `f9_before` has the line before the first change: right this early, and 102 cycles per hop faster. `kws1_2p32` is the session `long`: the unmodified firmware past 2^32 samples in one stream.

**Controls, on each target:** `fast_old`, `t24_fast_old` and `s48_plain_old` in `sim` (lines before the two changes) and `long_trial` in `free` (the lines of the first trial). Each one fails in the hop that the simulation had given.

**How it was judged.** Three ways, all against `reference/oracle.py`: a CRC for each block of up to 4,096 hops, the CRC-32 that the PL counts over all words, and the words themselves around every point where a counter goes back. Bitstream, images, programs and receipts are checked by hash. `test_check.py` changes the receipts of `k4_sim` in 23 ways and the judge refuses each one (`test_check_board.txt`).

**Limits.** The inputs are random samples that repeat after 1,009 hops (211 for `long_*`). They are sent as fast as the core takes them, not at the rate of a sensor. Shapes other than `f9` and `kws1` carry the weights of trained models but were not trained in that shape. No power was measured. The board's own clock was not set, so its dates are wrong; its durations are right.

**Files.** Per session: `session.json` (jobs and all hashes), `receipts.tar.gz` (as the board sent it), `summary.json` (the verdict of `check.py`). `*_rehearsal` is the same program against the RTL in Verilator (SIM). The images are not stored: `prepared_again.txt` shows that `prepare.py` builds all of them again with the same hashes.

**Afterwards.** The program folders were removed from the board and the relay was stopped. The H2T bitstream stays loaded with its SoC in reset.
