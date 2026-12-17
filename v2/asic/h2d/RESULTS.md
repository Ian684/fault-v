# P4 H2D: scan insertion on the H2 netlist (2026-12-17)

H2D is a DFT variant of H2: the s1 synthesized netlist with full scan inserted by OpenROAD DFT. It is **not** placed or
routed and does not replace the signed-off H2 (G9). Evidence classes: SYNTH (netlist), SIM (flush), formal equivalence
(eqy), ASIC_ESTIMATED (power).

## Scan insertion (`scan_h2d.tcl`, `run_scan_h2d.sh 8`)

- Input: `design_h2/runs/s1/06-yosys-synthesis/fault_v_asic_top.nl.v` (s1), sky130_fd_sc_hd TT.
- Output: `~/fv2_asic/ppa/h2d/scan_8/h2d_scan.nl.v`, sha256 `7310f4854b188589d3b71fa77ec9c35c297455dd9bb15bdd27178c61c26a5541`.
- 8 chains on core_clk: 7 × 912 + 1 × 908 = **7,292 scan cells** (7,289 `sdfxtp` and 3 `sdfsbp`; the 3 set-flops keep
  SET_B = reset_n). Ports `scan_enable_0`, `scan_in_0..7`, `scan_out_0..7` are added to `fault_v_asic_top`.
- The 18 SRAM macros are not in the chains (no SRAM BIST here; MBIST is a separate PRESILICON item).

## Checks

| Check | Result | Receipt |
|---|---|---|
| Chain flush (`flush_h2d.py`, xsim, scan_enable = 1, random scan_in on all 8 chains) | PASS: every chain's output equals its input delayed by exactly its length (912 × 7, 908), one unique lag per chain, 7,292 cells in total | p4_scan_flush_20261217T120134Z_c053a2 |
| Functional equivalence with scan off (eqy, s1 vs H2D, scan_enable = 0) | PASS: 60,181/60,181 equivalence points proven | wt-p1eqy: p1_eqy_equiv_h2d_20261217T112517Z_d188d5e |
| Scan-shift power, estimate (TT, 25 MHz, 50 % toggle activity, so2 netlist) | about 101 mW vs about 41 mW functional | evidence/g9/so2/power/power.log |

The first flush run (p4_scan_flush_20261217T115756Z_de0ff2) is kept: it found the same lengths, but its uniqueness check
failed because xsim's `$urandom` low bits repeat with short periods, so other lags also fit chains 0 and 2. The bench now
uses the high bits.

## ATPG (stuck-at), not complete

- **Fault** (`run_atpg_h2d.sh`): flattening and fault simulation of the full netlist ran out of memory (12 GB container).
  Small cuts (`atpg_tiny`, `atpg_selftest`) work: 100 % coverage on the test cut, so the flow is set up correctly.
- **Quaigh 0.0.6** (`run_quaigh_h2d.sh`): 215,097 gates, 365,366 unique stuck-at faults. 384 random patterns detect
  229,937 faults (**62.93 %**). The deterministic phase was killed at 12 GB (rc 137) at about 87 %. No final coverage
  number yet. Next step: rerun with about 14 GB when the machine is idle.

## Limits

- H2D is a netlist-level variant: no placement, no routing, no scan timing (shift or capture) and no test-mode STA.
- The power figure is a switching-activity estimate on the so2 (H2) netlist, not on H2D.
- Coverage is not established until the ATPG finishes.
