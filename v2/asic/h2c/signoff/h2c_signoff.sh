#!/usr/bin/env bash
# h2c_signoff.sh <flow run> <new tag>: the H2 so2 chain on a repaired H2C layout, runs/h2c_<run> (post, DRC, antenna, RCX, STA, IR, LVS, fill,
# verdict). Same steps and limits as h2_so2 (g9_k5r_so2.sh). Differences: design, input, tag, and in the fill step the exact li.1 selection
# (fill/mk_beol_deck.sh) and one density correction (fill/repair_density.py).
set -euo pipefail
. "$(dirname "$(realpath "${BASH_SOURCE[0]}")")/h2c_env.sh"
S=$(cd "$(dirname "$0")/../../h2/signoff" && pwd)
impl=h2c_c4j; run=$1; tag=$2
[[ $run =~ ^r[1-9][0-9]*$ && $tag =~ ^so[0-9]+[a-z]*$ ]] || { echo "usage: $0 <flow run, e.g. r97> <so tag>"; exit 2; }
I=$FV2_ASIC_ROOT/ppa/$FV2_PPA/$impl; WD=/work/ppa/$FV2_PPA/$impl; cd "$I"
frozen=inputs/${impl}_${tag}_frozen.odb
for f in "$frozen" "signoff/$tag" "signoff/logs/$tag.exit"; do [[ ! -e $f ]] || { echo "already exists: $f"; exit 1; }; done
python3 "$(dirname "$(realpath "${BASH_SOURCE[0]}")")/route_state.py" "$I" "$run"
cp "runs/h2c_$run/edit.odb" "$frozen"; cmp "runs/h2c_$run/edit.odb" "$frozen"; sha256sum "$frozen"
python3 "$S/prepare_post.py" "$impl" "$I/runs/h2c_$run/state_out.json" "$WD/$frozen" "$tag"
nice -n 5 bash "$S/run_flow.sh" "$impl" "$tag" "signoff/$tag/config_post.json" "signoff/$tag/state_post.json" /so/plain_cli.py 9000m 6
bash "$S/run_signoff.sh" "$impl" "$tag"
