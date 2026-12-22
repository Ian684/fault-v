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

## ATPG (stuck-at), complete (2026-12-22)

`atpg/run_atpg.sh`, evidence `p4_atpg_20261222T135713Z_c192521` (SIM + SAT on the scan netlist of `run_scan_h2d.sh`).

| Netlist, SRAM boundary | Faults | Detected | Untestable (proved) | Aborted | Fault coverage | Test coverage | Patterns |
|---|---:|---:|---:|---:|---:|---:|---:|
| H2D, outputs free and inputs observed | 465,836 | 462,792 | 3,037 | 7 | **99.35 %** | **99.9985 %** | 5,272 |
| H2D, outputs unknown and inputs not observed | 465,836 | 431,704 | 34,119 (11,138 without a path to an observed net) | 13 | 92.67 % | 99.9970 % | 5,414 |

- Fault list: stuck-at 0 and 1 on every input and output pin of the 60,104 logic cells and on D and Q of the 7,292 flops, before
  collapsing. Left out and not counted: clock, set and scan pins of the flops (43,758 faults, exercised by the chain flush
  only) and the SRAM macro pins (4,428 faults, MBIST). Test coverage = detected / (faults - untestable).
- The first row needs a way to load and observe the SRAM pins in test mode (bypass or RAM-sequential patterns), which the
  netlist does not have. The second row is what plain capture patterns reach today: 6.7 points lower.
- Method: random patterns with three-valued fault simulation, then one SAT problem per fault left (MiniSat, difference
  chain to the observed outputs). A fault counts as detected only if a stored pattern detects it in a last simulation from
  zero, as untestable only if the formula over every reachable output has no solution.
- Checks in the same run: 300 random circuits with 21,328 faults against an exhaustive simulator written separately (0
  disagreements); the functions of all 114 cell types used against the PDK Verilog models (1,719 input combinations, 0
  differences); 400 sampled fault sites built into the netlist and simulated by Icarus with the PDK models, 64 stored
  patterns each (51,072 to 51,200 comparisons per case, 0 differences).
- Run time 67 s, 0.2 GB, 3 threads. Earlier attempts, kept for the record:
  Fault (`run_atpg_h2d.sh`) ran out of memory at 12 GB on the full netlist; Quaigh 0.0.6 (`run_quaigh_h2d.sh`) reached
  62.93 % with 384 random patterns and was killed at 12 GB at about 87 % of its own fault list (365,366 collapsed faults).

## Limits

- H2D is a netlist-level variant: no placement, no routing, no scan timing (shift or capture) and no test-mode STA.
- The power figure is a switching-activity estimate on the so2 (H2) netlist, not on H2D.
- The coverage is for stuck-at faults on this unrouted netlist without timing: no transition, bridging or path-delay faults, no
  pattern replay on a tester format, and no fault coverage inside the SRAM macros.
