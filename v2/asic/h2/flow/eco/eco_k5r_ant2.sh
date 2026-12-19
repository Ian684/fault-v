#!/bin/bash
# k5r antenna round 2: r5 (resume of r4 iter 59, 12 nets cleared) reached DRC 0 at iter 17 on 2026-12-13 with 157 antenna
# violations left by check_antennas (r1 had inserted 3,576 diodes; route-final before r1 was 417 nets). Same settings as
# eco_k5r_ant1.sh (diode-only, margin 0, bounded 64-iteration DRT, drt_eco.tcl records DRC and check_antennas after) on r5's
# frozen 0-DRC output. No plateau watcher: r1 was stopped by it at 107 and r4 later showed the route keeps improving.
set -e
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
E=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/eco; I=$HOME/fv2_asic/ppa/$PPA/p860x590k5r
R=$I/runs/h2_eco_r5/01-openroad-detailedrouting
grep -q "ECO_RESULT DRC=0 " $I/eco/r5.log || { echo "r5 did not end at DRC 0"; exit 1; }
in=inputs/eco_r5_drc0_frozen.odb
: > $I/eco/clear_none.txt
cp -n $R/eco_final.odb $I/$in; sha256sum $R/eco_final.odb $I/$in
ECO_ROUTE_RUN=h2b_route ECO_ANT_MODE=diode_only ECO_ANT_MARGIN=0 FV2_MEM=${1:-7000m} bash $E/run_eco_h2.sh p860x590k5r 6 $in eco/clear_none.txt 64 1
