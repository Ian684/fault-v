# Built-in self test and scan compression of the H2 core (P9, ADR-0041)

`H2L` is the finished H2 netlist with test hardware around it. With `test_mode = 0` it works as before. RTL and layout of H2, H2D and
H2C do not change. Evidence class SYNTH and SIM: netlist before placement, stuck-at faults.

## Result

| Self test on the chip | Patterns | Time at 25 MHz | All 492,206 faults | The 465,836 faults of H2D |
|---|---|---|---|---|
| Without test points | 65,536 | | 86.47 % (of 488,474) | |
| **With test points** | 65,536 | 0.33 s | 97.50 % | 98.62 % |
| | 1,048,576 | 5.3 s | 98.25 % | **99.39 %** |
| Plain scan of H2D, for comparison | 5,272 | | | 99.35 % |

| Patterns from a tester | Patterns | Data (bits) | Smaller | All faults | Faults of H2D |
|---|---|---|---|---|---|
| Same netlist, 64 chains without compression | 1,097 | 17,556,388 | 1 | 98.5697 % | 99.7261 % |
| 4 inputs, 4 outputs | 1,122 | 1,202,784 | 14.6 times | 98.5697 % | 99.7261 % |
| **2 inputs, 2 outputs** (built) | 1,348 | 722,528 | **24.3 times** | 98.5695 % | 99.7259 % |
| 1 input, 1 output | 1,877 | 533,068 | 32.9 times | 98.5693 % | 99.7257 % |
| 2 and 2, only what the self test of 65,536 patterns left | 369 | 197,784 | | 98.5697 % | 99.7261 % |

The rule of ADR-0041 was at most 1 point lost at 5 times less data: 0.0002 points at 24.3 times. H2D counted the pins of its SRAM
macros as free inputs and outputs of the tester; here a bypass on the chip does this, and the faults of the bypass count too.

| Cost | H2 | H2D (8 plain chains) | H2L with test controller |
|---|---|---|---|
| Logic area (µm²) | 686,578 | 732,216 | 797,760: +16.2 % to H2, +9.0 % to H2D, +1.9 % when the 18 SRAM macros count |
| Worst setup slack at 40 ns, TT (ns) | 13.01 | 12.91 | 12.56 |

## How it works

- **SRAM bypass** (`dft.v`): in test mode the macros are off, their inputs go into scan flops and these replace the outputs. No
  unknown value reaches the logic. The SRAM itself is tested by the MBIST of H2D.
- **Test points** (`insert.py`): 128 nets can be forced and 256 observed, chosen on the network by fault simulation. More gave nothing.
- **Chains:** 8,002 flops (710 of them new) in 64 chains, 126 at most.
- **Self test** (`gen.py`, `h2l_test.sv`): a 64-bit LFSR with a phase shifter feeds the chains, a 64-bit register collects the
  responses, `pass` is high when its value is the expected one. 127 cycles per pattern.
- **Compression:** the same LFSR takes 2 bits per cycle from the tester; the seeds are solved as linear equations. Two outputs are
  XOR trees over the chains. `lbist.cpp` makes the patterns and simulates each fault again on the expanded ones.

## Checks

| Check | Result |
|---|---|
| Test hardware off = H2 | 9,131 next states and outputs proved equal for any value of the new flops. Two swapped flops and `test_mode = 1` are found |
| Netlist with the PDK's Verilog cells, 8 patterns | signature of the model, `pass` = 1 |
| Repeated good runs | 5 runs of 256 patterns from different start values: same signature. 16,384 patterns: signature of the model. Wrong expected value: `pass` = 0 |
| **600 faults injected into the running self test** | 583 signatures equal the prediction bit by bit (406 found, 177 that the model calls silent stay silent), 16 faults in the scan path found, 1 fault opens the bypass and gives unknown values. None wrong |
| Compressed patterns on the netlist | 1,348 patterns, 339,696 bits compared, 0 wrong, twice. One changed bit is found |
| Generator with a wrong tap | wrong signature, `pass` = 0 |

## Limits

- Stuck-at faults only; no transition faults, no layout, no other corners.
- 7,040 faults are not found (7,033 proved untestable in test mode, 7 given up). 5,764 of them are in the added test hardware, for
  example on the side of its multiplexers that only the normal mode uses.
- Faults in the test controller itself are not counted.
- Counts of patterns change by about 1 % between runs, because the program uses several threads. The coverage does not.

## Files

`run.py` runs `all.sh` in WSL (about 12 minutes) and writes the receipt. `flow.sh`: test hardware, mapping, chains. `chains.py`: network
for the fault simulator of `asic/h2d/atpg/`. `check.py`, `gates.py`, `sim.cpp`: netlist runs. Result:
`evidence/runs/p9_lbist_20261223T140431Z_eef401/results.json`.
