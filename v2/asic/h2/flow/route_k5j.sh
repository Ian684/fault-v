#!/bin/bash
# k5j: k5's placement (state_route.json, read-only) re-routed with GRT-stage jumper-only antenna repair (adds no cells)
# and no LibreLane post-DRT antenna loop; the remaining antenna nets are repaired afterwards with eco_ant.sh.
# Why (2026-12-11): post-DRT diode repair on k5's 0-DRC route needs 10,899 diodes at margin 0 (2,030 nets) and DRT then
# fails with DRT-1231 (k5 eco r5); OpenROAD inserts jumpers only on global routes (k5 eco r6, mode "both", same diodes).
F=$(cd "$(dirname "$0")" && pwd)
bash "$F/run_route_variant.sh" p860x590k5 p860x590k5j \
  '{"GRT_ANTENNA_REPAIR_ITERS": 3, "GRT_ANTENNA_REPAIR_JUMPER_ONLY": true, "GRT_ANTENNA_REPAIR_MARGIN": 10, "DRT_ANTENNA_REPAIR_ITERS": 0}'
echo "exit $?" > "${FV2_ASIC_ROOT:-$HOME/fv2_asic}/ppa/h2/p860x590k5j/route.exit"
