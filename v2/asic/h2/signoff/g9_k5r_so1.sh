#!/bin/bash
# G9 H2 signoff attempt 1 on k5r. Input: eco round 8 (antenna round 4) output, 2026-12-13: route__drc_errors 0,
# antenna__violating__nets/pins 0, 3,806 antenna cells (route-final 417 antenna nets -> ECO r1 3,576 diodes -> r4/r5 reroute
# to DRC 0 -> ant2/ant3/ant4 diode rounds 157 -> 18 -> 4 -> 0). Chain: freeze odb -> prepare_post (signoff, not --dry)
# -> post flow (FillInsertion, StreamOut, KLayout DRC, CheckAntennas, RCX) -> run_signoff.sh (SDC, 3-RC STA, IR, LVS +
# negative control, native fill + density screens, verdict).
# Usage (WSL): bash g9_k5r_so1.sh        Progress: <impl>/signoff/logs/so1*.log
set -u
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
S=$(cd "$(dirname "$0")" && pwd); R=${FV2_ASIC_ROOT:-$HOME/fv2_asic}; impl=p860x590k5r; I=$R/ppa/$PPA/$impl; tag=so1
D=$I/runs/h2_eco_r8/01-openroad-detailedrouting
in=inputs/k5r_so1_frozen.odb
cp -n "$D/$TOP.odb" "$I/$in" && sha256sum "$D/$TOP.odb" "$I/$in" || exit 1
python3 "$S/prepare_post.py" $impl "$D/state_out.json" /work/ppa/$PPA/$impl/$in $tag || exit 1
nice -n 10 bash "$S/run_flow.sh" $impl $tag signoff/$tag/config_post.json signoff/$tag/state_post.json /so/plain_cli.py 9000m 4
echo "post exit $?"
bash "$S/run_signoff.sh" $impl $tag
echo "signoff exit $?"
