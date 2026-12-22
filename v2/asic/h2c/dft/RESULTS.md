# P4 on H2C: scan insertion and flush (2026-12-18)

Same method as H2D (`v2/asic/h2d/RESULTS.md`), applied to the H2C core netlist `fault_v_h2c_top` (synthesis h2c_s3,
with the Wishbone bridge). Not placed or routed: the routed H2C (`h2c_c3b`) is the non-scan netlist; putting scan into
the implemented H2C is a separate decision (area/route impact, test pins in the Caravel pin map).

| Step | Result | Evidence |
|---|---|---|
| Scan insertion (`run_scan_h2c.sh 8`, OpenROAD DFT, clock mix) | 8 chains: 7 x 1,412 + 1 x 1,407 = **11,291 scan cells** = every flop of h2c_s3 (11,288 `sdfxtp_2`, 3 `sdfsbp_2`); netlist sha256 `3b4a0ff2a44995007fbb775dbedb0200c1cb1512cf9334d6adc9a82022480732` | SYNTH, `~/fv2_asic/ppa/h2c_dft/scan_8/` |
| Chain flush (`flush_h2c.py`, xsim zero-delay, scan_enable = 1, random scan_in, 3,800 cycles) | **PASS**: each chain's output equals its input delayed by exactly its length, one unique lag per chain, 2,388-2,393 checked bits per chain | SIM, `evidence/runs/p4_h2c_scan_flush_20261218T121034Z_c02647` |

Not done on H2C: SRAM MBIST. Scan-off equivalence and ATPG: below, on the h2c_s4 netlist.

## Redo on h2c_s4 (current RTL with H2T-4 and H2T-5, 2026-12-19)

`run_scan_h2c.sh 8 h2c_s4`: 8 chains, 7 x 1,417 + 1 x 1,415 = **11,334 scan cells** = every flop of h2c_s4; netlist sha256
`dd6a3cf1d9b5697b6358fe78148344406ceb18dd3542354d7ff5ba59d26a5de8` (`~/fv2_asic/ppa/h2c_dft/scan_8/`; the h2c_s3 result
above was moved to `scan_8_h2c_s3/`). Flush (`flush_h2c.py`, expected total from `H2C_FLOPS`, default 11334): **PASS**,
`p4_h2c_scan_flush_20261218T191346Z_892e29`.

## Scan-off equivalence on h2c_s4 (2026-12-22): PROVED

`scan_off_equiv.py`, evidence `p4_h2c_scan_off_equiv_20261222T135940Z_522c1a6`. The scan netlist is the synthesized netlist with its flops replaced: all
79,340 logic cells, 18 SRAM macros and 11,334 flops keep their name, and the 233,844 input pins and 169 output ports compared have the
same driver. Every flop became its scan version with SCE on the port `scan_enable_0`, whose liberty next state with SCE = 0 is that of the
plain flop (clock and set unchanged). With `scan_enable_0` = 0 the two are the same circuit. Controls found: two swapped D nets (2
differences), a NAND2 turned into a NOR2 (1), one scan enable pin on a data net (1).

## ATPG (stuck-at) on the h2c_s4 scan netlist, complete (2026-12-22)

Generator, fault list and checks as for H2D (`v2/asic/h2d/atpg/`, `v2/asic/h2d/RESULTS.md`), evidence `p4_atpg_20261222T135713Z_c192521`.

| SRAM boundary | Faults | Detected | Untestable (proved) | Aborted | Fault coverage | Test coverage | Patterns |
|---|---:|---:|---:|---:|---:|---:|---:|
| Outputs free, inputs observed (needs an SRAM bypass or RAM-sequential patterns) | 624,238 | 620,075 | 4,159 | 4 | **99.33 %** | **99.9994 %** | 8,598 |
| Outputs unknown, inputs not observed (this netlist with plain capture patterns) | 624,238 | 588,851 | 35,383 (11,626 without a path to an observed net) | 4 | 94.33 % | 99.9993 % | 8,697 |

Left out: clock, set and scan pins of the flops (68,010 faults) and the SRAM macro pins (4,428). 8,598 patterns through 8 chains of at
most 1,417 flops are about 12.2 million shift cycles, 0.49 s at 25 MHz (THEORETICAL, no test timing was checked).
The routed H2C (so3, wrapper ws1) has no scan chains: these numbers describe the scan variant, not the layout.
