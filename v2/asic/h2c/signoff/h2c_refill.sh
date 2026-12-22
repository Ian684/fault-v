#!/usr/bin/env bash
# h2c_refill.sh <so tag>: only the fill steps of a finished sign-off again (the generated fill is reused if its input and tech are the same),
# then the verdict with the recorded codes of the other steps. The earlier fill files move to signoff/<tag>/fill/previous.*.
set -uo pipefail
. "$(dirname "$(realpath "${BASH_SOURCE[0]}")")/h2c_env.sh"
S=$(cd "$(dirname "$0")/../../h2/signoff" && pwd); impl=$IMPL; tag=$1
log=$FV2_ASIC_ROOT/ppa/$FV2_PPA/$impl/signoff/logs/${tag}_chain.log
last=$(grep ' SIGNOFF_END ' "$log" | tail -1); last=${last#* SIGNOFF_END }; [ -n "$last" ] || { echo "no finished chain: $log"; exit 1; }
bash "$S/fill/run_fill.sh" "$impl" "$tag"; fill=$?
steps=(); for kv in ${last% fill=*}; do steps+=(--step "${kv%%=*}" "${kv#*=}"); done
echo "$(date -Is) SIGNOFF_END ${last% fill=*} fill=$fill" | tee -a "$log"
exec python3 "$S/signoff_verdict.py" "$impl" "$tag" --root "$FV2_ASIC_ROOT" "${steps[@]}" --step fill "$fill"
