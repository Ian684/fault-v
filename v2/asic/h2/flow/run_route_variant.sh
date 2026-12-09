#!/usr/bin/env bash
# G9 H2: re-run only the route stage of an existing implementation with config_route.json overrides,
# reusing its placement (state_route.json) read-only. Writes a new implementation directory.
# Usage (WSL): bash run_route_variant.sh <base impl> <new impl> '<json overrides>'
set -uo pipefail
F=$(cd "$(dirname "$0")" && pwd); R=${FV2_ASIC_ROOT:-$HOME/fv2_asic}
B=$R/ppa/h2/$1; I=$R/ppa/h2/$2; [ -e "$I" ] && { echo "$I exists"; exit 1; }
mkdir -p "$I/logs" "$I/inputs"
cp "$B/state_route.json" "$I/"
cp "$B/inputs/netlist_path" "$B/inputs/identity.sha256" "$I/inputs/"
cp -r "$B/scripts" "$I/"
python3 - "$B/config_route.json" "$I/config_route.json" "$3" "/work/ppa/h2/$1/" "/work/ppa/h2/$2/" <<'PY'
import json, sys
src, dst, ov, old, new = sys.argv[1:]
t = open(src).read()
c = json.loads(t)
c.update(json.loads(ov))
json.dump(c, open(dst, 'w'), indent=2); open(dst, 'a').write('\n')
print('overrides', ov)
PY
echo "base=$1 overrides=$3" > "$I/inputs/variant.txt"
(cd "$I" && sha256sum config_route.json state_route.json >> inputs/identity.sha256)
bash "$F/run_h2.sh" "$2" route
