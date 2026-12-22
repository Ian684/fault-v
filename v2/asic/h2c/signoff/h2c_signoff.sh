#!/usr/bin/env bash
# h2c_signoff.sh <clean ECO round> <new tag>: the H2 so2 chain on an H2C ECO round (post, DRC, antenna, RCX, STA, IR, LVS, fill,
# verdict). Same steps, limits, deck and fill settings as h2_so2 (g9_k5r_so2.sh); only the design, input and tag differ.
set -euo pipefail
export FV2_PPA=h2c FV2_TOP=fault_v_h2c_top
export FV2_ASIC_ROOT=${FV2_ASIC_ROOT:-$HOME/fv2_asic}
S=$(cd "$(dirname "$0")/../../h2/signoff" && pwd)
impl=h2c_c4j; round=$1; tag=$2
[[ $round =~ ^[1-9][0-9]*$ && $tag =~ ^so[0-9]+[a-z]*$ ]] || { echo "usage: $0 <round> <so tag>"; exit 2; }
I=$FV2_ASIC_ROOT/ppa/$FV2_PPA/$impl; WD=/work/ppa/$FV2_PPA/$impl; cd "$I"
frozen=inputs/${impl}_${tag}_frozen.odb
for f in "$frozen" "signoff/$tag" "signoff/logs/$tag.exit"; do [[ ! -e $f ]] || { echo "already exists: $f"; exit 1; }; done
eco=(runs/h2_eco_r"$round"/*-openroad-detailedrouting)
[[ ${#eco[@]} == 1 && -f ${eco[0]}/state_out.json && $(cat "eco/r$round.exit") == 0 ]] || { echo "need a finished ECO round"; exit 1; }
D=${eco[0]}
python3 - "$D/eco_result.json" <<'PY'
import json, sys
r = json.load(open(sys.argv[1]))
if r['native_DRC'] != 0 or r['antenna_nets'] != 0:
    raise SystemExit(f"round is not clean: {r}")
PY
cp "$D/$FV2_TOP.odb" "$frozen"; cmp "$D/$FV2_TOP.odb" "$frozen"; sha256sum "$frozen"
python3 "$S/prepare_post.py" "$impl" "$I/$D/state_out.json" "$WD/$frozen" "$tag"
nice -n 5 bash "$S/run_flow.sh" "$impl" "$tag" "signoff/$tag/config_post.json" "signoff/$tag/state_post.json" /so/plain_cli.py 9000m 6
FILL_TECH=sky130A-GDS-dense-FOM-c.tech BEOL_MEM=12000m bash "$S/run_signoff.sh" "$impl" "$tag"
