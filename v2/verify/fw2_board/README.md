# Board run of the fixed firmware (ADR-0038)

Does the firmware of commit `adf656b` count its samples right on the real board, over whole periods of its counters and past 2^32 samples? Results: `evidence/runs/fw2_board_*` (BOARD_MEASURED), the rehearsal in the same folder (SIM).

| File | What it does | Where |
|---|---|---|
| `prepare.py` | builds the firmware images, the input streams and `session.json` with every hash | PC |
| `board_host.py`, `stream_host.c` | load the approved bitstream, run every job from a reset, write receipts. They judge nothing | board, as root (Python 3.6, its own gcc) |
| `rehearse.cpp`, `rehearse.sh` | the same board program against the RTL of the board design in Verilator | WSL |
| `check.py` | judges the receipts with `reference/oracle.py`: CRC per block, the CRC-32 that the PL counts over all words, counters, kept words, and the cycles per hop against the rehearsal | PC |
| `test_check.py` | changes the receipts in 23 ways; `check.py` has to refuse each one | PC |

Sessions, for each target (`k4` = `fv2-pynq-k4_75`, `h2t` = `fv2-pynq-h2t-k4_62`):

- `sim`: the 23 cases of `verify/soc/wrap32.py`, with exactly the images and streams of the RTL simulation. The counters start just before the point where they go back. Three cases are controls with the old lines.
- `free`: 9 jobs from a normal start. Three of them run through a whole period of the counters, two are controls or cost measurements.
- `long`: one trained speech model, unmodified firmware, 4,296,007,680 samples, so past 2^32.

```
python prepare.py k4 sim <folder>                                    # one at a time
python3 board_host.py <folder> <receipts>                            # on the board, about 1 s (sim), 25 min (free), 55 to 65 min (long)
python check.py <folder> <receipts> <summary.json> [<receipts of the rehearsal>]
```

A run on the board needs the owner's approval each time. The program leaves the SoC in reset and the bitstream loaded.
