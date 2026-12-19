#!/bin/bash
# k5j round 2 = rerun of round 1 (same input, same settings): round 1 was killed by the Windows reboot of 2026-12-12 02:30 at 387 violations.
# Original round-1 notes: k5j round 1: diode-only antenna repair at ratio margin 0 on k5j's 0-DRC route, then an 8-thread bounded DRT
# (drt_eco.tcl records DRC and check_antennas after). Source: runs/h2_route/06-openroad-detailedrouting/$TOP.odb
# (DRT 0 at iter 51, 2026-12-11 14:24 +0800; 1,241 antenna nets after DRT vs 2,030 for k5). The LibreLane route stage went on
# and stopped at stage 62 (KLayout render: "multiple top cells"), after DRT, RCX, STA and stream-out.
# Runs detached in WSL; the plateau watcher is started beside it.
set -e
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
E=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/eco; A=$E/../analysis; I=$HOME/fv2_asic/ppa/$PPA/p860x590k5j
D=$I/runs/h2_route/06-openroad-detailedrouting
[ -s $D/$TOP.drc ] && { echo "DRT report not empty"; exit 1; }
in=inputs/k5j_drt0_frozen.odb
mkdir -p $I/eco $I/inputs; : > $I/eco/clear_none.txt
[ -e $I/$in ] || cp $D/$TOP.odb $I/$in; sha256sum $D/$TOP.odb $I/$in
bash $A/plateau_detach.sh p860x590k5j 2
ECO_ANT_MODE=diode_only ECO_ANT_MARGIN=0 FV2_MEM=${1:-7000m} bash $E/run_eco_h2.sh p860x590k5j 2 $in eco/clear_none.txt 64 1
