#!/bin/bash
# k5r round 2: round 1 (3,576 diodes, margin 0) went 39,173 -> 107 DRC and was plateau-stopped at iter 31 (108,108,107).
# 71 of the 107 sit in 1650..1700 x 2300..2350 um (dmem banks[2] top-right corner, the k5 hotspot), 19 at 1650..1700 x
# 1700..1750; 92 shorts + 15 spacing on met1/met2/met3, 66 nets. Freeze r1's iter-30 snapshot (its report exists, so
# it is complete), clear only the 66 nets named in that report (not a whole box, unlike k5 r3 which clearing 169 nets
# made worse), and re-route with no new diodes.
set -e
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
E=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/eco; A=$E/../analysis; I=$HOME/fv2_asic/ppa/$PPA/p860x590k5r
R=$I/runs/h2_eco_r1/01-openroad-detailedrouting
in=inputs/eco_r1_drt_iter30_frozen.odb
cp -n $R/drt_iter30.odb $I/$in; sha256sum $R/drt_iter30.odb $I/$in
grep -oE 'net:[^ ]+' $R/$TOP.drc-30.rpt | sed 's/^net://' | sort -u > $I/eco/clear_r2.txt
echo "violations $(grep -c 'violation type' $R/$TOP.drc-30.rpt), nets $(wc -l < $I/eco/clear_r2.txt)"
pkill -f "plateau_stop.sh p860x590k5r 2" || true; bash $A/plateau_detach.sh p860x590k5r 2
ECO_ROUTE_RUN=h2b_route FV2_MEM=${1:-7000m} bash $E/run_eco_h2.sh p860x590k5r 2 $in eco/clear_r2.txt 64 0
