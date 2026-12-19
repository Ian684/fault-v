#!/bin/bash
# k5 round 6: antenna (ECO_ANT_MODE, default both: jumpers then diodes) repair at ratio margin 0 on the first-pass 0-DRC result, then a multi-threaded
# bounded detailed route (drt_eco.tcl records DRC and check_antennas after).
# Source: runs/h2_route/06-openroad-detailedrouting/drt-run-0/$TOP.odb, written 2026-12-07 04:43:23 +0800,
# 2 s after drt-run-0/$TOP.drc-32.rpt (0 bytes, "Number of violations = 0" at iter 32) and before
# LibreLane's antenna loop (margin 10, 12,476 diodes, pass 2 restarted at 162,044). Only the step-level drt_iterN.odb
# snapshots were overwritten by pass 2; this per-pass copy was not (found 2026-12-11).
# Round 5 (diode_only, 10,899 diodes) failed in DRT iter 2: DRT-1231 "Pin _094866_/S0 does not have access point" (a mux4
# at (1154.6, 2331.0) left boxed in by 6 new diodes). Jumpers reroute segments to a higher layer and add no cells.
# Runs detached in WSL; the plateau watcher is started beside it.
set -e
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
E=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/eco; A=$E/../analysis; I=$HOME/fv2_asic/ppa/$PPA/p860x590k5
src=$I/runs/h2_route/06-openroad-detailedrouting/drt-run-0/$TOP.odb
[ -s $I/runs/h2_route/06-openroad-detailedrouting/drt-run-0/$TOP.drc-32.rpt ] && { echo "iter 32 report not empty"; exit 1; }
in=inputs/k5_pass1_drt0_frozen.odb
mkdir -p $I/eco $I/inputs; : > $I/eco/clear_none.txt
cp -n $src $I/$in; sha256sum $src $I/$in
bash $A/plateau_detach.sh p860x590k5 6
ECO_ANT_MODE=${ECO_ANT_MODE:-both} ECO_ANT_MARGIN=0 FV2_MEM=${1:-7000m} bash $E/run_eco_h2.sh p860x590k5 6 $in eco/clear_none.txt 64 1
