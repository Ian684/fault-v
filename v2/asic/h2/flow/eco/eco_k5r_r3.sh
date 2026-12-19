#!/bin/bash
# k5r round 3: round 2 (clear the 66 named nets of r1 iter 30) got worse, 107 -> plateau 226 at iter 18, as k5 r3 did.
# So the best checkpoint stays r1 iter 30 (107 DRC; 71 in 1650..1700 x 2300..2350, the dmem banks[2] top-right corner).
# The handover's lesson is that this corner needs placement, not more DRT. First use of the placement ECO on H2
# (place_eco.tcl, the W24 H1 move_diode pattern): pad the logic cells in the hotspot box by 2 sites, re-legalize with
# bounded displacement (10 um), incremental GRT, clear the wires of every net on a moved cell, then a bounded DRT round
# with no new diodes. No cell is added or removed.
set -e
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
E=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/eco; A=$E/../analysis; I=$HOME/fv2_asic/ppa/$PPA/p860x590k5r
in=inputs/eco_r1_drt_iter30_frozen.odb; out=inputs/k5r_place_eco_r3.odb
sha256sum $I/$in
[ -e $I/$out ] || bash $E/run_place_eco.sh p860x590k5r $in $out eco/clear_r3.txt 1640 2285 1715 2365 2 10 10
[ -s $I/$out ] || { echo "placement ECO wrote no odb"; exit 1; }
echo "nets to clear: $(wc -l < $I/eco/clear_r3.txt)"; sha256sum $I/$out
pkill -f "plateau_stop.sh p860x590k5r 3" || true; bash $A/plateau_detach.sh p860x590k5r 3
ECO_ROUTE_RUN=h2b_route FV2_MEM=${1:-7000m} bash $E/run_eco_h2.sh p860x590k5r 3 $out eco/clear_r3.txt 64 0
