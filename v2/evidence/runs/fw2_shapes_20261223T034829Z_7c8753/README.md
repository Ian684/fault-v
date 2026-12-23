# Random model shapes over one whole period of the firmware's counters (ADR-0038)

SIM without RTL: the firmware source (`runtime/fw2/fv2_main.c` of adf656b), compiled for a PC with a model of the sequencer, as in `fw2_long.py`. Clean commit 8193974.
Command: `cd v2/verify/soc; python fw2_shapes.py 1 300`. 131 s. `meta.json` lists every shape with its result.

| | |
|---|---:|
| shapes drawn (at least one of total stride and number of frames is not a power of two) | 300 |
| rejected by the compiler | 16 |
| accepted, run from the start over one whole period of the counters | 284 |
| **right in every hop** | **284** (339 million hops together) |
| of these with `-DFAST_GAP` | 201 |
| frames in the window | 1 to 688 |
| total stride | 4 to 1024 |
| window in samples | 24 to 266,688 |

**Control.** The same shapes with the three lines of the first trial, which are not in the firmware: 23 are wrong. All of them have a window of 32,768 samples or more, where those lines overflow (24 of the shapes are that long).
So the test finds this kind of error.

Checked are the counts for the sequencer, the slots of the head ring and the sums of the averaging head. The strides and windows are random, so the classes would have no meaning and are not compared.
The RTL runs are in `fw2_regress_20261223T033521Z_246b4a`.
