# Firmware regression after the second change of the sample counter (ADR-0038)

SIM: RTL of the whole SoC with behavioural SRAM models, xsim 2022.2, clean commit adf656b. Every hop is compared with the oracle.
Command: `cd v2/verify/soc; python fw2_regress.py`. 49 tests, all ended as they must, 289 s. `meta.json` has every result and the input hashes.

| Group | Tests | Result |
|---|---:|---|
| `whole`: the firmware source on a PC over the whole range of its counters, with a model of the sequencer and no RTL (`fw2_long.py`, 22 settings) | 1 | 18 settings right, 4 controls found |
| `wrap`: trained models, nine runs across 2^32 samples and one from the start | 10 | every hop right |
| `wrap`: the line before the first change put back (`fast_old`, control) | 1 | wrong from the hop of the wrap on, 7 of 24 right |
| `wrap`: four shapes that are not powers of two, at the points where a counter goes back and from the start | 10 | every hop right |
| `wrap`: such shapes without the new lines (`t24_fast_old`, `s48_plain_old`, controls) | 2 | wrong classes without an error (7 of 40 right); stop with an error after 13 right hops |
| `soc`: the FAST_GAP runs of G7 and G8 | 12 | every hop right, the same cycles per hop as at 161d78a |
| `h2t`: the same build on the H2T core | 1 | every hop right, the same cycles per hop as at 161d78a |
| `mut`: ten mutants of G7 and their control run | 11 | control passes, 10 of 10 detected |
| `fv2c`: compiler tests | 1 | all pass |

The four shapes: 24 frames (`t24`), total stride 48 (`s48`), 700 frames with total stride 48 and a window of 33,600 samples (`long`), total stride 96 with a flat head (`flat96`). No trained model has one of
them; the first three use the weights of the bearing model with other strides and windows, the last one those of a speech model. The oracle is the reference, so the classes have no meaning.

**Limits of this test.** The RTL runs a few hops around each point, with the counters of the firmware set to a value that a real run reaches. `fw2_long.py` covers all hops in between, but its sequencer is a model
that only checks the counts it is given, the ring slots and the sums of the averaging head. Nothing here ran on the board.
