#!/usr/bin/env bash
# RC round 4 on rc2's result (rc3 was worse: discarded, kept as a failed run). rc2 (+ rc2a1): DRC 0, antenna 0, hold clean (+0.137 ns), setup +8.15 ns, max cap 0;
# left: max slew 24 (max corner; 13 nom), all on clknet_1_1_0_clk (clkbuf_16 already; 3.84 mm, 1.02 mm on met1/met2).
# rc3 rerouted it (wire only): router kept met1/met2, wire 4.26 mm, slew 24 (nom 18), cap 1, hold 3 -> worse. rc4: split the
# clock net (one clkbuf_16 per side, halfway to the group) and upsize buf_4 drivers of the detour nets instead of rebuffering.
set -euo pipefail
I=${FV2_ASIC_ROOT:-$HOME/fv2_asic}/ppa/h2/p860x590k5r; R=runs/h2_eco_rrc2a1/01-openroad-detailedrouting
cd "$I"; grep -q "ECO_RESULT DRC=0 antenna=0 " eco/rrc2a1.log
cp -n $R/fault_v_asic_top.odb inputs/rc2a1_route_frozen.odb; sha256sum $R/fault_v_asic_top.odb inputs/rc2a1_route_frozen.odb
RC_IN_ODB=inputs/rc2a1_route_frozen.odb RC_IN_STATE=$R/state_out.json \
RC_IN_NL=signoff/rc2/runs/rc2/1-openroad-fillinsertion/fault_v_asic_top.nl.v \
RC_IN_STA=signoff/rc2/runs/rc2_sta/1-openroad-staprepnr bash "$(dirname "$0")/run_rc_h2.sh" rc4
