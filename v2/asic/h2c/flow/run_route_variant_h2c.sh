#!/usr/bin/env bash
# P5 H2C: v2/asic/h2/flow/run_route_variant.sh for ppa/h2c (re-run only the route stage of an existing implementation
# with config_route.json overrides, reusing its placement state_route.json read-only; writes a new impl directory).
# Usage (WSL): [FV2_MEM=9000m] bash run_route_variant_h2c.sh <base impl> <new impl> '<json overrides>'
set -uo pipefail
F=$(cd "$(dirname "$0")" && pwd); R=${FV2_ASIC_ROOT:-$HOME/fv2_asic}
B=$R/ppa/h2c/$1; I=$R/ppa/h2c/$2; [ -e "$I" ] && { echo "$I exists"; exit 1; }
mkdir -p "$I/logs" "$I/inputs"
cp "$B/state_route.json" "$I/"
cp "$B/inputs/netlist_path" "$B/inputs/identity.sha256" "$I/inputs/"
cp -r "$B/scripts" "$I/"
python3 - "$B/config_route.json" "$I/config_route.json" "$3" <<'PY'
import json, sys
src, dst, ov = sys.argv[1:]
c = json.load(open(src)); c.update(json.loads(ov))
json.dump(c, open(dst, 'w'), indent=2); open(dst, 'a').write('\n')
print('overrides', ov)
PY
echo "base=$1 overrides=$3 mem=${FV2_MEM:-6000m}" > "$I/inputs/variant.txt"
(cd "$I" && sha256sum config_route.json state_route.json >> inputs/identity.sha256)
bash "$F/run_h2c.sh" "$2" route
