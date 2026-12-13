#!/usr/bin/env bash
# RC round 2 on rc1's result. rc1 (+ antenna rounds rc1a1/a2): DRC 0, antenna 0, hold clean (WS +0.137 ns), setup +8.14 ns;
# left: max slew 85 pins (max corner; 13 nom), max cap 8 (max corner).
set -euo pipefail
I=${FV2_ASIC_ROOT:-$HOME/fv2_asic}/ppa/h2/p860x590k5r; R=runs/h2_eco_rrc1a2/01-openroad-detailedrouting
cd "$I"; grep -q "ECO_RESULT DRC=0 antenna=0 " eco/rrc1a2.log
cp -n $R/fault_v_asic_top.odb inputs/rc1a2_route_frozen.odb; sha256sum $R/fault_v_asic_top.odb inputs/rc1a2_route_frozen.odb
RC_IN_ODB=inputs/rc1a2_route_frozen.odb RC_IN_STATE=$R/state_out.json \
RC_IN_NL=signoff/rc1/runs/rc1/1-openroad-fillinsertion/fault_v_asic_top.nl.v \
RC_IN_STA=signoff/rc1/runs/rc1_sta/1-openroad-staprepnr bash "$(dirname "$0")/run_rc_h2.sh" rc2
