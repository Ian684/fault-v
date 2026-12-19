#!/bin/bash
# k5r round 1: diode-only antenna repair at ratio margin 0 on k5r's 0-DRC route (run_h2b: grt -> post-GRT repair -> DRT;
# DRT 0 at iter 43, 2026-12-12), then a bounded 8-thread DRT (drt_eco.tcl records DRC and check_antennas after).
# Route-final metrics before this round: antenna 417 nets / 432 pins, route DRC 0, hold WS +0.071 ns (0 vio), setup WS +10.64 ns,
# max slew 3, max cap 1 (pre-RCX estimates). Same settings as eco_k5j_ant2.sh; the input is frozen first.
set -e
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
E=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/eco; A=$E/../analysis; I=$HOME/fv2_asic/ppa/$PPA/p860x590k5r
D=$I/runs/h2b_route/06-openroad-detailedrouting
[ "$(cat $I/logs/b_route.exit)" = 0 ] || { echo "route did not exit 0"; exit 1; }
[ -s $D/$TOP.drc ] && { echo "DRT report not empty"; exit 1; }
in=inputs/k5r_drt0_frozen.odb
mkdir -p $I/eco $I/inputs; : > $I/eco/clear_none.txt
[ -e $I/$in ] || cp $D/$TOP.odb $I/$in; sha256sum $D/$TOP.odb $I/$in
bash $A/plateau_detach.sh p860x590k5r 1
ECO_ROUTE_RUN=h2b_route ECO_ANT_MODE=diode_only ECO_ANT_MARGIN=0 FV2_MEM=${1:-7000m} bash $E/run_eco_h2.sh p860x590k5r 1 $in eco/clear_none.txt 64 1
