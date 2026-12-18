# P4 on H2C: scan insertion and flush (2026-12-18)

Same method as H2D (`v2/asic/h2d/RESULTS.md`), applied to the H2C core netlist `fault_v_h2c_top` (synthesis h2c_s3,
with the Wishbone bridge). Not placed or routed: the routed H2C (`h2c_c3b`) is the non-scan netlist; putting scan into
the implemented H2C is a separate decision (area/route impact, test pins in the Caravel pin map).

| Step | Result | Evidence |
|---|---|---|
| Scan insertion (`run_scan_h2c.sh 8`, OpenROAD DFT, clock mix) | 8 chains: 7 x 1,412 + 1 x 1,407 = **11,291 scan cells** = every flop of h2c_s3 (11,288 `sdfxtp_2`, 3 `sdfsbp_2`); netlist sha256 `3b4a0ff2a44995007fbb775dbedb0200c1cb1512cf9334d6adc9a82022480732` | SYNTH, `~/fv2_asic/ppa/h2c_dft/scan_8/` |
| Chain flush (`flush_h2c.py`, xsim zero-delay, scan_enable = 1, random scan_in, 3,800 cycles) | **PASS**: each chain's output equals its input delayed by exactly its length, one unique lag per chain, 2,388-2,393 checked bits per chain | SIM, `evidence/runs/p4_h2c_scan_flush_20261218T121034Z_c02647` |

Not done on H2C: scan-off equivalence (eqy, as done for H2D), ATPG (blocked on memory, same as H2D), SRAM MBIST.

## Redo on h2c_s4 (current RTL with H2T-4 and H2T-5, 2026-12-19)

`run_scan_h2c.sh 8 h2c_s4`: 8 chains, 7 x 1,417 + 1 x 1,415 = **11,334 scan cells** = every flop of h2c_s4; netlist sha256
`dd6a3cf1d9b5697b6358fe78148344406ceb18dd3542354d7ff5ba59d26a5de8` (`~/fv2_asic/ppa/h2c_dft/scan_8/`; the h2c_s3 result
above was moved to `scan_8_h2c_s3/`). Flush (`flush_h2c.py`, expected total from `H2C_FLOPS`, default 11334): **PASS**,
`p4_h2c_scan_flush_20261218T191346Z_892e29`.
