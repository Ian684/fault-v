# Clock gating of the H2C core (P9, ADR-0041)

Yosys 0.62 (`clockgate`) replaces enable flops by `sky130_fd_sc_hd__dlclkp_4` gating cells. The RTL and the finished H2C layout do
not change. Evidence class SYNTH: netlists before placement, TT, 25 MHz, ideal clock, no clock tree and no wires.

| Netlist | Gating cells | Cell area with SRAM macros left out (µm²) | Setup / hold slack (ns) |
|---|---|---|---|
| `ref`: usual synthesis | 0 | 981,883 | 13.92 / 0.10 |
| `cg0`: same, sync reset kept out of the flops | 0 | 962,931 | 13.89 / 0.10 |
| `cg4`: groups of 4 flops or more | 344 | 889,492 | 13.72 / 0.10 |
| **`cg8`** | **337** (9,697 of 11,289 flops) | **887,739** (−7.8 % to `cg0`) | 13.60 / 0.10 |
| `cg16` | 252 | 892,968 | 13.69 / 0.10 |

| Power (mW), activity of the gate-level speech run | `cg0` | `cg8` | Change |
|---|---|---|---|
| Inference: total | 37.10 | 28.63 | **−22.8 %** |
| Inference: without the 18 SRAM macros | 11.93 | 3.45 | −71.0 % |
| Idle: total | 36.43 | 27.86 | −23.5 % |
| Idle: without the SRAM macros | 11.25 | 2.69 | −76.1 % |

- **SRAM:** 25.17 mW in every window. The OpenRAM model counts power at every clock edge, also without an access, so gating the
  logic does not touch it. After gating it is 88 % of the total.
- **Same function:** ABC proves all 12,484 next states and outputs equal, `cg0` against `cg8` and `ref` against `cg0`. A wrong enable
  and two swapped flop inputs are found.
- **Same behaviour:** four gate-level speech runs (two netlists, flops starting at 0 and at 1) give the same 64 words, the same four
  classes and the same cycle numbers.
- **Not covered:** clock tree, placement, wires, other corners. A clock tree adds clock power to both netlists, so these
  percentages are not the saving of a finished chip.

## The fault that the proof found

The first gated netlist lost the reset of 11 flops. After `dfflegalize`, a plain `opt` merges the sync reset back into the flop
(`$_SDFFE_`), and `clockgate` then stops its clock with the enable alone, also during reset. `synth.sh` now uses `opt -nosdff` and
stops when such a flop is left. The gate-level runs of that netlist failed too, but they started from X, and so did a correct
netlist later; only the proof shows the fault.

## Files

`all.sh <v2> <work>`: `synth.sh`, `sta.sh`, `prove.sh` (with `cut.py`), about 6 minutes in WSL. `gls.py`: gate-level run, about 8 minutes.
`collect.py`: power and receipt. Result: `evidence/runs/p9_clockgate_20261223T120628Z_31c290/results.json`.

The gate-level receipts carry the name of the H2C script, `p6_h2c_gls_gate_20261223T*`. Used: `115745Z_22c58b`, `4b0c20` (`cg0`), `f26018`,
`2a04d6` (`cg8`). Kept but not used: `113407Z_*` and `114505Z_15949f` (stopped by hand), `114025Z_c11fe3` and `114505Z_ed0564` (netlist with the lost
reset), `114025Z_4b48d3` (correct run of an earlier plain netlist), `115152Z_*` (flops starting at X).
