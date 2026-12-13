#!/usr/bin/env bash
# Continue an RC round whose ECO route (stage E) ended DRC 0 but antenna > 0: diode-only antenna rounds (same settings as
# eco/eco_k5r_ant2-4.sh: ECO_ANT_MODE=diode_only, margin 0, 64 iterations, each on the previous round's frozen output),
# then the remaining run_rc_h2.sh stages (route_check .. metrics) on the first round that ends DRC 0 / antenna 0.
# Usage (WSL): bash rc_antenna_tail_h2.sh rc1 [max rounds, default 4]
set -euo pipefail
steps=(ant route_check post_prep post sdc sta_prep sta hash metrics)
declare -A codes=(); stage=ant
finish() { local rc=$? k line=RC_TAIL_END; codes[$stage]=$rc; for k in "${steps[@]}"; do line+=" $k=${codes[$k]:-skipped}"; done; echo "$line"; }
trap finish EXIT
next() { codes[$stage]=0; stage=$1; }
src=$(cd "$(dirname "$0")" && pwd); so=$(cd "$src/../../signoff" && pwd)
export FV2_ASIC_ROOT="${FV2_ASIC_ROOT:-$HOME/fv2_asic}" PYTHONDONTWRITEBYTECODE=1
root=$FV2_ASIC_ROOT; impl=p860x590k5r; wd=/work/ppa/h2/$impl; top=fault_v_asic_top
cd "$root/ppa/h2/$impl"
[[ $1 =~ ^rc[0-9]+[a-z]*$ ]] || { echo "usage: bash rc_antenna_tail_h2.sh rc1 [rounds]" >&2; exit 2; }
tag=$1; max=${2:-4}; dir=rc/$tag; post=signoff/$tag
[[ -s $dir/reguide.odb && ! -e $post ]] || { echo "rc $tag not at the antenna stop" >&2; exit 1; }
state() { python3 "$src/rc_state_h2.py" "$1" "$tag" "${@:2}"; }
prev=h2_eco_r$tag; : > eco/clear_none.txt
for k in $(seq 1 "$max"); do
    grep -q "ECO_RESULT DRC=0 " eco/r"${prev#h2_eco_r}".log || { echo "$prev did not end at DRC 0" >&2; exit 1; }
    if grep -q "ECO_RESULT DRC=0 antenna=0 " eco/r"${prev#h2_eco_r}".log; then break; fi
    in=inputs/${prev#h2_eco_r}_drc0_frozen.odb
    cp -n runs/$prev/01-openroad-detailedrouting/eco_final.odb "$in"; sha256sum "$in"
    r=${tag}a$k
    if [[ -e eco/r$r.exit ]]; then prev=h2_eco_r$r; continue; fi   # resumed run: round already done
    ECO_ROUTE_RUN=h2b_route ECO_ANT_MODE=diode_only ECO_ANT_MARGIN=0 FV2_MEM=8000m \
        bash "$src/../eco/run_eco_h2.sh" "$impl" "$r" "$in" eco/clear_none.txt 64 1 || true
    prev=h2_eco_r$r
done
next route_check
e=runs/$prev/01-openroad-detailedrouting
# run_rc_h2.sh's route_check already wrote the hashes of its unclean stage-E route: keep them under another name.
[[ -e $dir/route_sha256.json && ! -e $dir/route_sha256_E.json ]] && mv "$dir/route_sha256.json" "$dir/route_sha256_E.json"
state route "$e/eco_result.json" "$e/state_out.json" "$e/$top.odb"
next post_prep
python3 "$so/prepare_post.py" "$impl" "$e/state_out.json" "$wd/$e/$top.odb" "$tag"
next post
bash "$so/run_flow.sh" "$impl" "$tag" "$post/config_post.json" "$post/state_post.json" /so/plain_cli.py 8000m 4
next sdc
fill=$(ls -d "$post"/runs/"$tag"/*-openroad-fillinsertion); mkdir "$post/sdc"
python3 "$so/gen_signoff_sdc.py" "$fill/$top.nl.v" "$post/sdc" > "$dir/sdc.log" 2>&1
next sta_prep
python3 "$so/prepare_lvs_sta.py" "$impl" "$tag" --stage sta-ir
next sta
bash "$so/run_flow.sh" "$impl" "${tag}_sta" "$post/config_sta3.json" "$post/state_sta.json" /work/h1ref/sta310_cli.py 6000m 2
next hash
a=$(ls -d "$dir"/runs/repair/*-openroad-repairdesignpostgrt 2>/dev/null | head -1)
state finish "$dir"/{inventory.json,plan.json,plan.tcl,dirty_nets.txt,reguide.odb} \
    "$e"/{state_out.json,eco_result.json,"$top.odb"} "$fill/$top.nl.v" \
    "$post"/runs/{"$tag","${tag}_sta"}/final/metrics.json
next metrics
state check
