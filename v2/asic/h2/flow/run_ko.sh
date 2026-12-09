#!/usr/bin/env bash
# G9 H2: full re-implementation of p860x590 from the floorplan with floorplan obstructions (FP_OBSTRUCTIONS: no
# placement sites are generated there, so taps/endcaps and rows are cut around them).
# Usage (WSL): bash run_ko.sh <new impl name> "<x0 y0 x1 y1>" [...]   (um)
# History: p860x590k added a hard dbBlockage after anchoring instead; RepairDesignPostGPL failed DPL-0033 because the
# floorplan tap cells sat inside the blockage (kept as a failed run).
set -uo pipefail
F=$(cd "$(dirname "$0")" && pwd); R=${FV2_ASIC_ROOT:-$HOME/fv2_asic}
impl=$1; shift; I=$R/ppa/h2/$impl
step() { echo "== $1 $(date -u +%FT%TZ)"; }
step setup; bash "$F/run_h2.sh" "$impl" setup s1 860 590 || exit 1
python3 - "$I/config_floorplan.json" "$@" <<'PY'
import json, sys
p = sys.argv[1]; c = json.load(open(p))
c['FP_OBSTRUCTIONS'] = [[float(v) for v in s.split()] for s in sys.argv[2:]]
json.dump(c, open(p, 'w'), indent=2); open(p, 'a').write('\n')
print('FP_OBSTRUCTIONS', c['FP_OBSTRUCTIONS'])
PY
(cd "$I" && sha256sum config_floorplan.json >> inputs/identity.sha256)
for s in floorplan anchor place late rules route; do
    step $s; bash "$F/run_h2.sh" "$impl" "$s" || exit 1
done
step done
