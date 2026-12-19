#!/bin/bash
# G9 H2 signoff attempt 2 on k5r. Input: RC round rc5's route (eco round rrc5), 2026-12-14: DRC 0, antenna 0; rc5 post +
# 3-RC STA all metric checks pass (hold WS +0.137 ns, setup WS +8.40 ns, max slew/cap/fanout 0).
# History: so1 FAIL (hold 57, slew 3,040, cap 278, FOM density 185 windows) -> RC rounds rc1 (resize/rebuffer/hold) ->
# rc2 -> rc3 (wire-only clock reroute, worse, discarded) -> rc4 from rc2 (clock split, buf_4 -> buf_6) -> rc5 (1 resize).
# Post FillInsertion uses decap cells (c833b09); native fill uses tech c (24da30f); BEOL fill DRC needs 12 GB with decaps.
# Usage (WSL): bash g9_k5r_so2.sh        Progress: <impl>/signoff/logs/so2*.log
set -u
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
S=$(cd "$(dirname "$0")" && pwd); R=${FV2_ASIC_ROOT:-$HOME/fv2_asic}; impl=p860x590k5r; I=$R/ppa/$PPA/$impl; tag=so2
D=$I/runs/h2_eco_rrc5/01-openroad-detailedrouting
grep -q "ECO_RESULT DRC=0 antenna=0 " "$I/eco/rrc5.log" || { echo "rc5 route not clean"; exit 1; }
in=inputs/k5r_so2_frozen.odb
cp -n "$D/$TOP.odb" "$I/$in" && sha256sum "$D/$TOP.odb" "$I/$in" || exit 1
python3 "$S/prepare_post.py" $impl "$D/state_out.json" /work/ppa/$PPA/$impl/$in $tag || exit 1
nice -n 10 bash "$S/run_flow.sh" $impl $tag signoff/$tag/config_post.json signoff/$tag/state_post.json /so/plain_cli.py 9000m 4
echo "post exit $?"
FILL_TECH=sky130A-GDS-dense-FOM-c.tech BEOL_MEM=12000m bash "$S/run_signoff.sh" $impl $tag
echo "signoff exit $?"
