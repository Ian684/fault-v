#!/usr/bin/env bash
# P5 H2C: full implementation with floorplan obstructions, as v2/asic/h2/flow/run_ko.sh (H2 k5 keep-outs given on the
# command line). Usage (WSL): bash run_ko_h2c.sh <impl> <synth_tag> "<x0 y0 x1 y1>" [...]   (um); stops after <last stage> if STOP_AFTER is set.
set -uo pipefail
F=$(cd "$(dirname "$0")" && pwd); R=${FV2_ASIC_ROOT:-$HOME/fv2_asic}
impl=$1; synth=$2; shift 2; I=$R/ppa/h2c/$impl
step() { echo "== $1 $(date -u +%FT%TZ)"; }
step setup; bash "$F/run_h2c.sh" "$impl" setup "$synth" 860 590 || exit 1
python3 - "$I/config_floorplan.json" "$@" <<'PY'
import json, sys
p = sys.argv[1]; c = json.load(open(p))
c['FP_OBSTRUCTIONS'] = [[float(v) for v in s.split()] for s in sys.argv[2:]]
json.dump(c, open(p, 'w'), indent=2); open(p, 'a').write('\n')
print('FP_OBSTRUCTIONS', c['FP_OBSTRUCTIONS'])
PY
(cd "$I" && sha256sum config_floorplan.json >> inputs/identity.sha256)
for s in floorplan anchor place late rules route; do
    step $s; bash "$F/run_h2c.sh" "$impl" "$s" || exit 1; [ "${STOP_AFTER:-}" = "$s" ] && { step "stopped after $s"; exit 0; }
done
step done
