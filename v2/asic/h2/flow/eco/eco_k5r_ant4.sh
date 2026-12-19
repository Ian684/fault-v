#!/bin/bash
# k5r antenna round 4: ant3 (eco round 7) ended DRC 0 (iter 14), antenna 18 -> 4. Same settings on its frozen output.
set -e
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
E=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/eco; I=$HOME/fv2_asic/ppa/$PPA/p860x590k5r
R=$I/runs/h2_eco_r7/01-openroad-detailedrouting
grep -q "ECO_RESULT DRC=0 " $I/eco/r7.log || { echo "r7 did not end at DRC 0"; exit 1; }
in=inputs/eco_r7_drc0_frozen.odb
: > $I/eco/clear_none.txt
cp -n $R/eco_final.odb $I/$in; sha256sum $R/eco_final.odb $I/$in
ECO_ROUTE_RUN=h2b_route ECO_ANT_MODE=diode_only ECO_ANT_MARGIN=0 FV2_MEM=${1:-7000m} bash $E/run_eco_h2.sh p860x590k5r 8 $in eco/clear_none.txt 64 1
