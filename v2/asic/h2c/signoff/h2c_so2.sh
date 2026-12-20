#!/usr/bin/env bash
# Usage: bash h2c_so2.sh <clean RC tag>. post_input.json selects any antenna tail.
set -euo pipefail
export FV2_PPA=h2c FV2_TOP=fault_v_h2c_top
export FV2_ASIC_ROOT=${FV2_ASIC_ROOT:-$HOME/fv2_asic}
H=$(cd "$(dirname "$0")/../../h2" && pwd)
S=$H/signoff
[[ $# == 1 && $1 =~ ^rc[0-9]+[a-z]*$ ]] || { echo "Expected a clean RC tag"; exit 2; }
impl=h2c_c4j
tag=so2
cd "$FV2_ASIC_ROOT/ppa/$FV2_PPA/$impl"
frozen=inputs/${impl}_${tag}_frozen.odb
for path in "$frozen" "signoff/$tag" signoff/logs/"$tag"*; do
    [[ ! -e $path && ! -L $path ]] || { echo "Already exists: $path"; exit 1; }
done
odb=$(python3 "$H/flow/rc/rc_state_h2.py" so-input "$1")
cp -n "$odb" "$frozen"
cmp "$odb" "$frozen"
sha256sum "$odb" "$frozen"
python3 "$S/prepare_post.py" "$impl" "$PWD/${odb%/*}/state_out.json" "/work/ppa/$FV2_PPA/$impl/$frozen" "$tag"
nice -n 10 bash "$S/run_flow.sh" "$impl" "$tag" "signoff/$tag/config_post.json" \
    "signoff/$tag/state_post.json" /so/plain_cli.py 9000m 4
FILL_TECH=sky130A-GDS-dense-FOM-c.tech BEOL_MEM=12000m bash "$S/run_signoff.sh" "$impl" "$tag"
