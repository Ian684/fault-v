# G9 H2 routing handover (2026-12-11)

Live state of the H2 route for the next session. WSL data root: `~/fv2_asic/ppa/h2/` (Ubuntu-D). Scripts: `v2/asic/h2/flow/`.
Run WSL scripts from PowerShell as `wsl -d Ubuntu-D -- bash /mnt/e/.../script.sh` (Git Bash needs `MSYS_NO_PATHCONV=1`).

## Running now (2026-12-11)
- **p860x590k5j eco round 1** (`flow/eco/eco_k5j_ant1.sh`, plateau watcher `p860x590k5j 1`): see the k5j rows of the history table.
  Open issue for signoff: KLayout render saw multiple top cells in the Magic stream-out GDS (SRAM orphan cells).
- **p860x590k5j** (container `fv2h2-p860x590k5j-route`, launched detached by `flow/route_k5j.sh`): k5's placement re-routed
  with GRT-stage jumper-only antenna repair (3 iters, margin 10; adds no cells) and no LibreLane post-DRT antenna loop
  (`DRT_ANTENNA_REPAIR_ITERS 0`). Pre-repair check 2,347 antenna nets. Ends with `route.exit`. Then: if DRT reaches 0,
  `eco_ant.sh`-style diode round on what is left (its eco round needs an `eco_final.odb`; take the route's DRT output).
- Why not post-DRT repair on k5's 0-DRC result: that result survived in
  `p860x590k5/runs/h2_route/06-openroad-detailedrouting/drt-run-0/fault_v_asic_top.odb` (sha256 7badfe4f..., frozen as
  `inputs/k5_pass1_drt0_frozen.odb`; only the step-level snapshots were overwritten). k5 eco r5 (diode-only, margin 0):
  2,030 nets, 10,899 diodes, DRT 75,401 -> 19,353, then DRT-1231 "Pin _094866_/S0 does not have access point" (mux4 at
  1154.6, 2331.0 boxed in by 6 diodes). k5 eco r6 (`ECO_ANT_MODE=both`): same 10,899 diodes, so stopped by hand
  (`eco/r6.exit.note`): OpenROAD adds jumpers only on global routes.
- k6 eco round 1 ended by plateau stop at iter 50 with 187 violations (2026-12-11T00:26Z): 168 nets, x 1617..1844, y 1877..2654,
  53 at the bottom-right corner of dmem banks[2] (1660, 1880), inside the existing placement keep-out (routing, not placement).
  k6 is parked; k5 r5 is the lead.

## Next steps
1. Progress: `grep -a 'Number of violations' ~/fv2_asic/ppa/h2/p860x590k5j/logs/route.log | tail`.
2. At 0 DRC: diode round on the remaining antenna nets (fewer diodes than r5's 10,899, so less pin-access crowding).
3. If it plateaus: bin the violations; if they sit at macro-channel corners, add keep-outs and re-implement (`run_ko.sh`), as k4->k5->k6.
4. If the host sleeps/reboots: `bash eco/resume_snap.sh p860x590k6 h2_eco_r1 <next round>` (resumes from the second-newest snapshot).
5. After 0 DRC and 0 antenna: signoff (fill/RCX, 3-RC STA, KLayout DRC, LVS + negative control, IR/EM), >=3 trials, power,
   40/50 MHz, ADR for keep-outs and flow deviations, G09_REPORT, E41-E45. Nothing of the G9 route work is committed yet.

## History (all runs kept)
| impl / round | what | end |
|---|---|---|
| p860x590 | original | DRT 160 plateau; ECO 93 |
| k (dbBlockage after anchoring) | | DPL-0033 |
| k2, k3 | single / low keep-outs | 229 / aborted |
| k4 | 10 bottom-corner keep-outs | 26 at iter 36; net-clearing ECOs worse (1,108 / ~240) |
| k4g | GRT_MACRO_EXTENSION 2 | GRT-0116 |
| k5 | k4 + "990 2330 1060 2445" | **DRT 0 at iter 32**; LibreLane post-DRT antenna loop (2,170 ant., 12,476 diodes) restarted DRT at 162,044, single-threaded; the last completed iterations were 2,226 -> 2,144 -> 3,981 and the next one was at 40% (3,981) when a reboot killed it (corrected 2026-12-17; WSL `KILLED_BY_REBOOT.txt` still says 2226); the step-level iter-32 snapshot was overwritten (the per-pass copy in drt-run-0 survived) |
| k5a | k5 + GRT-stage diodes | 36,369 at iter 10, stopped by user decision |
| k5 eco r1-r2 | resume pass-2 snapshot, 8 threads | r1: last completed iteration 1,487, killed by a reboot while the next was at 40% with 1,483 (corrected 2026-12-17) -> r2 1,469 plateau; ~1,300 in 1645..1730 x 2280..2340 (banks[2] top-right corner) |
| k5 eco r3-r4 | clear 169 nets in that box | 3,199 plateau (auto-stopped) |
| k6 | k5 + top-corner keep-outs | eco r1 (resume of iter 9): 187 plateau at iter 50 |
| k5 eco r5 | ant. repair (margin 0, 10,899 diodes) on pass-1 0-DRC odb | DRT-1231 in iter 2 |
| k5 eco r6 | same, ECO_ANT_MODE=both | same diodes; stopped by hand |
| k5j | k5 placement, GRT jumper-only antenna repair (2,523 -> 434 nets, ~3,800 jumpers), no post-DRT loop | **DRT 0 at iter 51** (5 h 20 min); 1,241 antenna nets after DRT; LibreLane stopped at stage 62 KLayout render ("multiple top cells", after stream-out) |
| k5j eco r1 | diode-only, margin 0, on k5j's 0-DRC odb (sha256 b70a1c3c..., `inputs/k5j_drt0_frozen.odb`): 6,051 diodes | running (`flow/eco/eco_k5j_ant1.sh`) |

Why DRT is slow late: DRT routes one worker clip (~7x7 GCells of 6.9 um) per thread and an iteration waits for the slowest clip;
when the remaining violations sit in 2-4 clips at a congested macro corner, only 1 core works (93-100 % CPU) for 40 min - 2.7 h per
iteration. The cure is placement (keep-outs), not more DRT iterations.

**2026-12-12:** k5j eco r1 was killed by the Windows reboot at 02:30 +0800, at 387 DRC violations after about 10 h
(the trend was 2,343 → 1,832 → 387). Rerun as r2 (`flow/eco/eco_k5j_ant2.sh`): same frozen input (sha256 b70a1c3c…)
and the same settings, started 07:3x +0800. Marker: `p860x590k5j/eco/r1.killed.txt`.

**2026-12-12 (later): direction change — k5j is rehearsal-only; k5r is the signoff lead.**
- The signoff chain (`signoff/`) ran end to end on k5j's 0-DRC odb (tag `dry_post`): KLayout precheck DRC 0 (817 rule checks),
  LVS clean with the shifted-pin negative control detected (43 errors), IR worst 0.58 mV. But the 3-RC STA showed max RC slew
  12,695 / cap 1,515 / hold -0.176 ns (30 paths), setup +8.31 ns; 1,510 violating drivers, mostly buf_1.
- Cause: the H2 route stage went straight from the clock-rules state to GlobalRouting..DRT and never ran H0/H1's post-GRT
  repair (RepairDesignPostGRT + ResizerTimingPostGRT). H1 hit the same gap (746 vs 10,053 buffers) and redid it as h1b
  rather than a large post-route ECO. H2 does the same: `flow/run_h2b.sh` (= `run_h1b.sh`), new impl **p860x590k5r** =
  k5 placement + k5j route overrides, stages grt -> repair -> route (DRT, no antenna loop). Chain log: PowerShell task
  output; per-stage logs `p860x590k5r/logs/b_*.log`, exits `logs/b_*.exit`.
- k5j eco r2 stopped by hand (`p860x590k5j/eco/r2.stopped.txt`, last DRT count 3,498).
- Density: LibreLane's KLayout.Density is skipped for sky130A and FillInsertion adds no dummy metal/FOM (every layer below
  its minimum in all 1,247 windows). Ported H1's W25 fill chain: `signoff/fill/run_fill.sh <impl> <tag>` (native Magic
  fill, FOM/LI repair, die-aware sliding density, grid, full FOM, compose, BEOL interaction DRC); rehearsal on k5j dry_post.
- Next for k5r: route 0 DRC -> diode ECO rounds (eco_k5j_ant*.sh pattern) -> RC ECO if STA needs it (H1 rc1c/rc4r/rc5
  rules) -> `signoff/prepare_post.py` + `run_flow.sh` post -> `run_signoff.sh` -> `fill/run_fill.sh` -> filled GDS DRC.

### 2026-12-12 k5j fill rehearsal result (tag dry_post; rehearsal only)
- Fill generation rc 0, checks rc 0, BEOL rc 0 (5,495 s, 7.0 GB).
- BEOL deck (`fill_beol.rdb`): 155 categories, 0 items (clean).
- Sliding density: SLIDING_DENSITY_COMPLETE False. Failed windows: FOM 257, LI 2, MET5 31. All global densities pass. This must be fixed before the k5r signoff.
- The wrapper reported success despite the density failure. This is Codex r1 t2 #4; the signoff_verdict.py work on branch codex/g9-signoff-verdict makes it a FAIL.
- k5r DRT at the time of writing: 3,734 violations after iteration 10 (120,059 at iteration 0), converging.

### 2026-12-12 k5r route done; antenna ECO r1 started
- `run_h2b.sh` chain (grt, repair, route) all exit 0. DRT reached 0 at iter 43 (120,059 at iter 0); `logs/b_route.exit` = 0.
- Route-final metrics (pre-RCX): antenna 417 nets / 432 pins (k5j had 1,241), hold WS +0.071 ns with 0 violations,
  setup WS +10.64 ns, max slew 3, max cap 1.
- ECO r1 (`flow/eco/eco_k5r_ant1.sh`) uses the frozen input `inputs/k5r_drt0_frozen.odb`: diode-only, margin 0,
  64-iteration bounded DRT. `run_eco_h2.sh` gained `ECO_ROUTE_RUN` (default `h2_route`; `h2b_route` for run_h2b impls).

### 2026-12-12 k5r ECO r1 result; r2 started
- r1 (diode-only, margin 0): 1,725 antenna violations before repair, 3,576 diodes inserted. DRT went 39,173 -> 8,379 ->
  ... -> 660 -> 364 -> 123 -> 108 -> 107; plateau-stopped at iter 31 (exit 137 = the watcher's kill, not a crash).
- Remaining 107 (iter-30 report): 92 shorts + 15 metal spacing; met1 77, met2 22, met3 8; 66 nets. 71 in
  1650..1700 x 2300..2350 um (dmem banks[2] top-right corner, the same hotspot as k5), 19 in 1650..1700 x 1700..1750.
- r2 (`flow/eco/eco_k5r_r2.sh`): input r1 iter-30 snapshot frozen as `inputs/eco_r1_drt_iter30_frozen.odb`; clears only
  the 66 nets named in the report (k5 r3 cleared a whole box of 169 nets and got worse); no new diodes; 64 iterations.
- After DRC 0: check_antennas on the result; if antennas remain, a further diode round on that net set.
- r2 result: 107 -> 2,637 -> ... -> 372 -> 226, plateau-stopped at iter 18. Clearing the named nets made it worse (as k5 r3).
  Best checkpoint stays r1 iter 30 (107).
- r3 (`flow/eco/eco_k5r_r3.sh`): first H2 use of the placement ECO (`place_eco.tcl`): pad the cells in
  1640..1715 x 2285..2365 by 2 sites, re-legalize (10 um max), incremental GRT, clear nets on moved cells, DRT with no new
  diodes, input r1 iter 30.
- r3 result: placement ECO padded 177 cells, moved 104, cleared 194 nets (cells 131,077 unchanged). DRT 5,335 -> ... -> 738
  -> 290 -> 289, plateau-stopped at iter 15; 289 = 254 shorts, 34 spacing, 1 cut short; 156 in 1650..1700 x 2300..2350,
  104 in 1700..1750 x 2300..2350 (the hotspot widened). Worse than r1.
- r4 (`flow/eco/eco_k5r_r4.sh`): resume r1 iter 30 (107) with nothing cleared, no diodes, no plateau watcher, 64 iters,
  because r2 dropped 818 -> 372 after three flat iterations.
- r4 result: 107 -> 100 -> 31 -> 24 -> 19 -> 16 -> 15 -> ... -> 9 -> 7 (iter 47), flat at 7 for iters 47-59; WSL restarted
  during iter 60 (host reboot 2026-12-13), so the task shows exit 4 but was interrupted, not failed. Best checkpoint
  `runs/h2_eco_r4/.../drt_iter59.odb` sha256 54073aa4.... All 7 are met1/met2 Shorts in 1663..1687 x 2306..2321 um (the same
  corner), naming 12 nets.
- r5 (`flow/eco/eco_k5r_r5.sh`): resume iter 59, clear only those 12 nets, no diodes, no watcher, 64 iters.
- r5 result: **DRC 0** (537 -> 202 -> ... -> 91 -> 31 -> 8 -> 0 at iter 17), `ECO_RESULT DRC=0 antenna=157 cleared=12`.
- ant2 (`flow/eco/eco_k5r_ant2.sh`, eco round 6): diode-only, margin 0, on r5's frozen 0-DRC output, 64 iters, no watcher.
  Result: DRT 5,631 -> 1,126 -> ... -> 6 -> 2 -> 1 -> 0 (iter 40), `ECO_RESULT DRC=0 antenna=18`.
- ant3 (`flow/eco/eco_k5r_ant3.sh`, eco round 7): same settings on r6's frozen output.
  Result: DRT 951 -> 141 -> ... -> 2 -> 1 -> 0 (iter 14), `ECO_RESULT DRC=0 antenna=4`.
- ant4 (`flow/eco/eco_k5r_ant4.sh`, eco round 8): same settings on r7's frozen output.
  Result: DRT 227 -> 29 -> 13 -> 0 (iter 3), **`ECO_RESULT DRC=0 antenna=0`**; state metrics route__drc_errors 0,
  antenna__violating__nets 0 / pins 0, 3,806 antenna cells. Routed odb sha256 d0c29632... frozen as `inputs/k5r_so1_frozen.odb`.
- Signoff attempt 1 (`signoff/g9_k5r_so1.sh`, tag so1): prepare_post accepted it as signoff input (not dry); post flow, then
  run_signoff.sh. Remember the k5j rehearsal's sliding-density failure (FOM 257, LI 2, MET5 31 windows) may recur in fill.
- so1 so far (2026-12-13): post exit 0 (KLayout precheck DRC 0, antenna nets/pins 0); LVS 0 errors / 0 unmatched;
  negative control (shifted pins) fails as required (43 errors, 24 unmatched pins). SDC rc 1: the k5j-tuned walker rejected
  k5r's PnR cells, so STA/IR were skipped; fixed in db6f046, rerun with `signoff/g9_k5r_so1_sta.sh` after the chain ends.
- so1 verdict (`signoff/so1/verdict.json`): FAIL. Pass: post DRC 0, antenna 0, LVS 0 / negative control 43, setup 0 vio
  (WS +8.09/+8.46/+8.89 ns max/nom/min), fanout 0, IR reported, BEOL fill DRC 0 items, dummy grid, FOM geometry.
  Fail: hold 57 vio (WS -0.361 max, -0.167 nom, -0.042 min), max slew 3,040 pins / 288 nets (267 driven by buf_1 with
  ~11-12 loads; clock root clknet_1_0_0_clk slew 2.54 ns vs 1.5), max cap 278, sliding density (FOM 185, LI 1, MET5 22).
- Fill with dense-FOM-c (2026-12-14): MET5 22 -> 0 failed windows; FOM 185 and LI 1 unchanged (identical numbers).
  Measured the shipped macro `sky130_sram_2kbyte_1rw1r_32x512_8.gds` (klayout): 683.1 x 416.5 um, FOM (65/20+65/44)
  density 0.109, LI 0.185, MET1 0.220. A 700 um window over one macro is 58 % macro, so it reaches 0.33 only if the other
  42 % has FOM >= 0.64, above the 0.57 maximum. The FOM sliding-density rule cannot be met with this macro by any
  placement or fill; it needs the owner's decision (documented macro-intrinsic exception vs. a different SRAM).
- **CORRECTION (same day): the two lines above are wrong.** Magic's native fill does place fill inside the macro
  footprints where the macro is empty (fill_repaired.gds.gz: 1.49 mm2 of 65/99 FOM fill inside the 5.12 mm2 of macros,
  and every other fill layer too), so the macro is not the binding limit. A macro-excluded FOM screen (same windows and
  limits) gives window min 0.205 / global 0.388: the shortfall is in the standard-cell channels, where NSDM/PSDM block FOM
  dummy fill and the rows carry only the cells' own diffusion. The owner's approval of a "macro exception" was given on
  that wrong premise and is withdrawn; no FOM exception exists. Fix: `prepare_post.py` now inserts sky130 decap cells
  (decap_12/8/6/4/3, MOS caps on VPWR/VGND) before plain fill cells in FillInsertion; rc1's post step uses it, then
  run_fill.sh on rc1 measures the effect.
- Next: (a) fill with `FILL_TECH=sky130A-GDS-dense-FOM-c.tech` (fill/mk_tech_c.sh); (b) RC ECO port of H1 run_rc_b2.sh
  (Codex task, branch codex/rc-eco-h2, folder flow/rc/), then DRC/antenna/STA clean, then signoff so2.
- If r4 does not reach 0: the corner needs a floorplan change. Candidates: diode repair that avoids the corner box, or a
  partial placement blockage at the banks[2] top-right corner and re-implementation (k6 tried full keep-outs: 187).

For a k5r RC ECO from the frozen so1 route, run `bash v2/asic/h2/flow/rc/run_rc_h2.sh rc1` from the repository root in WSL with a fresh round name. Check `RC_CHAIN_END` and `~/fv2_asic/ppa/h2/p860x590k5r/rc/rc1/metrics_check.json` after routing, RCX and three-corner STA. See `flow/rc/README.md` for inputs and full signoff requirements.

## 2026-12-14: H2 sign-off so2 PASS
- RC repair rounds (flow/rc): rc1 (284 resize, 4 rebuffer, 19 hold; antenna rounds rc1a1/a2) -> rc2 -> rc3 (wire-only
  reroute of clknet_1_1_0_clk: worse, kept as a failed run) -> rc4 from rc2 (clock split + buf_4 -> buf_6) -> rc5 (1 resize):
  post + 3-RC STA all pass.
- so2 (`signoff/g9_k5r_so2.sh`, fresh post + run_signoff on rc5): SIGNOFF_VERDICT PASS. Evidence `evidence/g9/so2/`,
  decision ADR-0031, report `G09_REPORT.md`. Open G9 rows: E41, E43 (average EM), E44, E45.

Note (2026-12-17, from the ecosystem's recomputation against the raw logs): iteration numbers in this history use two
conventions: k4/k5/k5a give 0-based iteration positions, while k5j "iter 51" and k6 "iter 50" are pass counts.
