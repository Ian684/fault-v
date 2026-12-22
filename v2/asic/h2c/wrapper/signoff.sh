#!/usr/bin/env bash
# signoff.sh <wrapper run> <frame run> <new tag> <core so tag>: the sign-off chain of the core (h2c_signoff.sh: post, DRC, antenna, RCX, STA, IR,
# LVS, fill, verdict; same scripts and limits) on user_project_wrapper, with the Caravel constraints wrapper.sdc.
set -euo pipefail
W=$(cd "$(dirname "$0")" && pwd); . "$W/../signoff/h2c_env.sh"
S=$(cd "$W/../../h2/signoff" && pwd); run=$1; frame=$2; tag=$3; P=$FV2_ASIC_ROOT/ppa/$FV2_PPA; impl=h2c_wrap; I=$P/$impl
export FV2_TOP=user_project_wrapper SDC_GEN=$W/wrapper_sdc.py CORE_ENDPOINTS=$P/h2c_c4j/signoff/$4/sdc/endpoints.json
[ -s "$CORE_ENDPOINTS" ]
for f in "$I/signoff/$tag" "$I/signoff/logs/$tag.exit"; do [[ ! -e $f ]] || { echo "already exists: $f"; exit 1; }; done
python3 "$W/prepare_signoff.py" "$P/h2c_c4j" "$P/wrap" "$run" "$frame" "$I" "$tag"
cd "$I"
python3 "$S/prepare_post.py" "$impl" "$I/inputs/${tag}_state.json" "/work/ppa/$FV2_PPA/$impl/inputs/${tag}_frozen.odb" "$tag"
post() { nice -n 5 bash "$S/run_flow.sh" "$impl" "$tag" "signoff/$tag/config_post.json" "signoff/$tag/state_post.json" /so/plain_cli.py 9000m 6; }
if [ "${PARALLEL:-}" = 1 ]; then post & else post; fi  # PARALLEL=1: see run_signoff.sh
bash "$S/run_signoff.sh" "$impl" "$tag"
