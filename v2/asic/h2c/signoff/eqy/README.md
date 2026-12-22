# H2C functional equivalence after routing

**Proved (2026-12-22)** with the register-correspondence method (`rc_h2c.py`, cases `rtl` and `route` of `run.py`), receipts under
`v2/evidence/runs/`:

| Step | Result | Receipt | Control |
|---|---|---|---|
| RTL to the synthesized `h2c_s4` | 12,565 of 12,565 cones, 11,334 flop pairs, 0 unmatched | `p1_eqy_rtl_20261222T065322Z_b23ff1d` | found, `p1_eqy_rtl_bad_20261222T141043Z_e56f8b6` |
| `h2c_s4` to the routed core of so3 (r106) | 12,565 of 12,565 | `p1_eqy_route_20261222T122311Z_e7b5f99` | found, `p1_eqy_route_bad_20261222T122313Z_5e07810` |
| routed core and wrapper RTL to the wrapper | `../../wrapper/equiv.py` | `equiv.json` of the wrapper's sign-off receipt | 3 found |

The rest of this file describes the older induction flow (cases `h2c_rtl`, `h2c_rtl_bad`), which was prepared and not run.
This standalone driver follows
H2's `equiv_rtl` Yosys flow. It does not require the H2 Python files or a
checkout of the H2C RTL on the launcher branch.

## Run after the ECO and other large jobs finish

From the worktree root in PowerShell, set `$nl` to the accepted round's
unpowered flat OpenROAD `nl` view under Ubuntu-D's `~/fv2_asic`. The example
uses the `so1` signoff tag, which can consume a later ECO round. Replace
the path if the final netlist lands elsewhere. Use the same
immutable file for both commands, running one at a time.

```powershell
$nl = 'ppa/h2c/h2c_c4j/signoff/so1/runs/so1/final/nl/fault_v_h2c_top.nl.v'
../venv/Scripts/python.exe -B v2/asic/h2c/signoff/eqy/run.py h2c_rtl --netlist $nl
../venv/Scripts/python.exe -B v2/asic/h2c/signoff/eqy/run.py h2c_rtl_bad --netlist $nl
```

Gold uses the ordered files from
`design_h2c/runs/h2c_s4/06-yosys-synthesis/config.json`, checked against
`design_h2c/source_identity_h2c_s4.sha256`. Preserve that staging area.
The synthesis output and standalone DFT flush netlist are not the gate input.
The driver accepts paths relative to the mount or starting with `/work/ppa/h2c/`.
It strips only H2's allowlisted decap, fill, tap and antenna diode cells,
retaining clock trees, ties, buffers and other ECO logic.

## Comparison boundary

* The `fault_v_h2c_top` RTL has **no scan or test-mode ports**. It is already
  functional. The c4j flow starts from `mapped_top_h2c_s4.v`, separate from
  DFT insertion. For an ordinary route there are no ties on either side.
* For an eight-chain DFT route, the driver makes the 17 extra gate ports
  internal. It ties `scan_enable_0 = 1'b0` to select functional D and
  `scan_in_0` through `scan_in_7` each to `1'b0`. It leaves `scan_out_0`
  through `scan_out_7` unobserved. Partial chains and unexpected ports
  abort preparation. There is no separate `test_mode` pin. Clock, reset,
  Wishbone, GPIO and UART inputs remain free on both sides.
* Both sides expose all 18 SRAMs. Read data are shared arbitrary inputs
  and macro inputs are comparison outputs. Both use `async2sync` before
  `equiv_make`, `equiv_simple -seq 5` and `equiv_induct -seq 5`.
  The result concerns functional logic under H2's induction assumptions.
  It does not establish reset reachability, SRAM internals, scan operation,
  timing or wrapper behavior.

## Read the receipts

Each launch creates `v2/evidence/runs/p1_eqy_<case>_<UTC>_<id>/` and a
matching job under `~/fv2_asic/`. Compare `meta.json` input hashes across
runs. Inspect `counts.json` for scan presence and removed cells, and
`summary.json` and `status_final.txt` for proof counts. The job retains
`gate.v` and the full Yosys log.

Require **PASS** (zero unproven cells) and **CONTROL_DETECTED** together.
The bad gate inverts only the observed `boot_error`, preserving internal
fanout. Its equivalence check must leave that specific output unproven.
The driver records the single `$equiv` cell driving `boot_error` in
`boot_cell.txt` and looks up its ID in the final status. Internal signal
aliases can change across ECO rounds.
As with H2 partition controls, the launcher returns zero for the expected
detection. A tool error, missing status, unrelated open point alone or
unexpected proof cannot satisfy the control. An unproven point alone is
not a counterexample.

## Resource planning

H2's `RESULTS.md` reports 332 s for partitioned route and 623 s for
partitioned RTL, with 149 RTL partitions open. Those are different jobs.
The H2 `equiv_h2d` receipt took 2,245 s and the H2D bad control took about
30 hours (see the Dec 19 handoff). H2C has 11,334 flops versus 7,292.
Plan for tens of hours to multiple days per case. H2 reports no measured
peak RSS. Budget the roughly 15 GB WSL host exclusively, with at least
8 GB free as a planning estimate. The launcher imposes no memory limit.

Run the generation tests without WSL or proof tools with
`../venv/Scripts/python.exe -B -m unittest v2.asic.h2c.signoff.eqy.test_h2c`.
