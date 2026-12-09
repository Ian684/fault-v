# G9 H2 routing handover (2026-12-09)

Live state of the H2 route for the next session. WSL data root: `~/fv2_asic/ppa/h2/` (Ubuntu-D). Scripts: `v2/asic/h2/flow/`.
Run WSL scripts from PowerShell as `wsl -d Ubuntu-D -- bash /mnt/e/.../script.sh` (Git Bash needs `MSYS_NO_PATHCONV=1`).

## Running now
- **p860x590k6, eco round 1** (container `fv2h2-eco-r1`): resumes the k6 detailed route from `inputs/h2_route_drt_iter9_frozen.odb`
  (the LibreLane route stage was killed by host sleep at DRT iter ~9, 12,973). k6 = k5 keep-outs + 10 top-corner keep-outs
  (`config_floorplan.json` FP_OBSTRUCTIONS). Log `eco/r1.log`; result `runs/h2_eco_r1/*/eco_result.json`, `eco_final.odb`.
- **Plateau stop** `analysis/plateau_stop.sh p860x590k6 1` (stops the container when the best count of the last 3 iterations is
  not >=1 % below the best before, after iter 10; writes `eco/r1.exit`). Runs detached inside WSL (started with
  `bash analysis/plateau_detach.sh p860x590k6 1`, log `eco/plateau_r1.log`; check with `pgrep -af plateau_stop`), because the
  PowerShell->wsl wrapper of a Claude background task can die on its own (seen as exit 1/4 while the job went on).
  Nothing notifies a Claude session when it fires: check `eco/r1.exit` / `eco/plateau_r1.log`.

## Next steps
1. Progress: `grep -a 'Number of violations' ~/fv2_asic/ppa/h2/p860x590k6/eco/r1.log | tail`; hotspots: `bash eco/bins_latest.sh p860x590k6 h2_eco_r1`.
2. If round 1 ends at 0 DRC: `bash eco/eco_ant.sh p860x590k6 1 2` (diode-only antenna repair at margin 0, then 8-thread DRT;
   replaces LibreLane's single-threaded post-DRT antenna loop). Not yet run on any design.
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
| k5 | k4 + "990 2330 1060 2445" | **DRT 0 at iter 32**; LibreLane post-DRT antenna loop (2,170 ant., 12,476 diodes) restarted DRT at 162,044, single-threaded, 2,226 when a reboot killed it; the iter-32 0-DRC snapshot was overwritten |
| k5a | k5 + GRT-stage diodes | 36,369 at iter 10, stopped by user decision |
| k5 eco r1-r2 | resume pass-2 snapshot, 8 threads | 1,483 (reboot) -> 1,469 plateau; ~1,300 in 1645..1730 x 2280..2340 (banks[2] top-right corner) |
| k5 eco r3-r4 | clear 169 nets in that box | 3,199 plateau (auto-stopped) |
| k6 | k5 + top-corner keep-outs | place/late/rules done; route resumed as eco r1 |

Why DRT is slow late: DRT routes one worker clip (~7x7 GCells of 6.9 um) per thread and an iteration waits for the slowest clip;
when the remaining violations sit in 2-4 clips at a congested macro corner, only 1 core works (93-100 % CPU) for 40 min - 2.7 h per
iteration. The cure is placement (keep-outs), not more DRT iterations.
