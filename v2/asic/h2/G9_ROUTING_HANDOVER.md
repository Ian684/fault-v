# G9 H2 routing handover (2026-12-11)

Live state of the H2 route for the next session. WSL data root: `~/fv2_asic/ppa/h2/` (Ubuntu-D). Scripts: `v2/asic/h2/flow/`.
Run WSL scripts from PowerShell as `wsl -d Ubuntu-D -- bash /mnt/e/.../script.sh` (Git Bash needs `MSYS_NO_PATHCONV=1`).

## Running now (2026-12-11)
- **p860x590k5, eco round 5** (container `fv2h2-eco-r5`, launched detached by `flow/eco/eco_k5_ant5.sh`): diode-only antenna
  repair at margin 0 on k5's **first-pass 0-DRC result**, then an 8-thread bounded DRT (64 iters). That result survived:
  `runs/h2_route/06-openroad-detailedrouting/drt-run-0/fault_v_asic_top.odb` (sha256 7badfe4f..., written 2 s after the
  empty iter-32 report, before LibreLane's antenna loop). Only the step-level `drt_iterN.odb` snapshots were overwritten;
  the earlier "overwritten" note was wrong. Frozen copy `inputs/k5_pass1_drt0_frozen.odb`. Antenna before repair 2,030 nets;
  10,899 diodes inserted. Log `eco/r5.log`; result `runs/h2_eco_r5/*/eco_result.json`.
- **Plateau stop** `analysis/plateau_stop.sh p860x590k5 5` runs detached in WSL (log `eco/plateau_r5.log`, writes `eco/r5.exit`;
  check with `pgrep -af plateau_stop`). Nothing notifies a Claude session when it fires.
- k6 eco round 1 ended by plateau stop at iter 50 with 187 violations (2026-12-11T00:26Z): 168 nets, x 1617..1844, y 1877..2654,
  53 at the bottom-right corner of dmem banks[2] (1660, 1880), inside the existing placement keep-out (routing, not placement).
  k6 is parked; k5 r5 is the lead.

## Next steps
1. Progress: `grep -a 'Number of violations' ~/fv2_asic/ppa/h2/p860x590k5/eco/r5.log | tail`; hotspots: `bash eco/bins_latest.sh p860x590k5 h2_eco_r5`.
2. If round 5 ends at 0 DRC and 0 antenna: go to step 5. At 0 DRC with antenna left: another `eco_ant.sh p860x590k5 5 6`.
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
| k5 | k4 + "990 2330 1060 2445" | **DRT 0 at iter 32**; LibreLane post-DRT antenna loop (2,170 ant., 12,476 diodes) restarted DRT at 162,044, single-threaded, 2,226 when a reboot killed it; the step-level iter-32 snapshot was overwritten (the per-pass copy in drt-run-0 survived) |
| k5a | k5 + GRT-stage diodes | 36,369 at iter 10, stopped by user decision |
| k5 eco r1-r2 | resume pass-2 snapshot, 8 threads | 1,483 (reboot) -> 1,469 plateau; ~1,300 in 1645..1730 x 2280..2340 (banks[2] top-right corner) |
| k5 eco r3-r4 | clear 169 nets in that box | 3,199 plateau (auto-stopped) |
| k6 | k5 + top-corner keep-outs | eco r1 (resume of iter 9): 187 plateau at iter 50 |
| k5 eco r5 | ant. repair (margin 0, 10,899 diodes) on pass-1 0-DRC odb | running |

Why DRT is slow late: DRT routes one worker clip (~7x7 GCells of 6.9 um) per thread and an iteration waits for the slowest clip;
when the remaining violations sit in 2-4 clips at a congested macro corner, only 1 core works (93-100 % CPU) for 40 min - 2.7 h per
iteration. The cure is placement (keep-outs), not more DRT iterations.
