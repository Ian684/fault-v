#!/usr/bin/env bash
# Next RC round on a finished round's result: bash g9_rc_next.sh <prev tag> <prev route round> <new tag>
# e.g. rc5 on rc4 whose clean route is antenna round rc4a1: bash g9_rc_next.sh rc4 rc4a1 rc5
# Runs the round and, if it stops at route_check with antenna > 0, the diode tail.
set -euo pipefail
prev=$1; route=$2; tag=$3; D=$(cd "$(dirname "$0")" && pwd)
I=${FV2_ASIC_ROOT:-$HOME/fv2_asic}/ppa/h2/p860x590k5r; R=runs/h2_eco_r$route/01-openroad-detailedrouting
cd "$I"; grep -q "ECO_RESULT DRC=0 antenna=0 " eco/r$route.log
cp -n $R/fault_v_asic_top.odb inputs/${route}_route_frozen.odb; sha256sum $R/fault_v_asic_top.odb inputs/${route}_route_frozen.odb
fill=$(ls -d signoff/$prev/runs/$prev/*-openroad-fillinsertion); sta=$(ls -d signoff/$prev/runs/${prev}_sta/*-openroad-staprepnr)
RC_IN_ODB=inputs/${route}_route_frozen.odb RC_IN_STATE=$R/state_out.json RC_IN_NL=$fill/fault_v_asic_top.nl.v RC_IN_STA=$sta \
    bash "$D/run_rc_h2.sh" "$tag" || bash "$D/rc_antenna_tail_h2.sh" "$tag" 4
