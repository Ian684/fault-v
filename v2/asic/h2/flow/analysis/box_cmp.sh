#!/usr/bin/env bash
# Hotspot box: cells before the post-DRT diode pass (route-stage input) vs after (ECO r2 input).
B="1645 2280 1730 2340"
in=$(python3 -c "import json;print(json.load(open('$HOME/fv2_asic/ppa/h2/p860x590k5/state_route.json'))['odb'].replace('/work/',''))")
echo "== before: $in"; bash /mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/analysis/box_odb.sh "$in" "$B"
echo "== after"; bash /mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/analysis/box_odb.sh ppa/h2/p860x590k5/inputs/eco_r1_drt_iter23_frozen.odb "$B"
