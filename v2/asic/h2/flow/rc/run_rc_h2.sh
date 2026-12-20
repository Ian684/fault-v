#!/usr/bin/env bash
# H1 run_rc_b2.sh + H2 run_eco_h2.sh and the post/STA part of run_signoff.sh.
set -euo pipefail
steps=(prepare inventory physical plan A B C C1 C2 D E route_check post_prep post sdc sta_prep sta hash metrics)
declare -A codes=()
stage=prepare
finish() {
    local rc=$? key line=RC_CHAIN_END
    codes[$stage]=$rc
    for key in "${steps[@]}"; do line+=" $key=${codes[$key]:-skipped}"; done
    echo "$line"
}
trap finish EXIT
next() { codes[$stage]=0; stage=$1; }

src=$(cd "$(dirname "$0")" && pwd)
so=$(cd "$src/../../signoff" && pwd)
export FV2_ASIC_ROOT="${FV2_ASIC_ROOT:-$HOME/fv2_asic}" PYTHONDONTWRITEBYTECODE=1
source "$src/rc_env.sh"
export FV2_MEM=8000m ECO_ROUTE_RUN=$route_run
root=$FV2_ASIC_ROOT
wd=/work/ppa/$PPA/$impl
image=ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302
cd "$root/ppa/$PPA/$impl"
[[ $# == 1 && $1 =~ ^rc[0-9]+[a-z]*$ ]] || { echo "usage: bash run_rc_h2.sh rc1" >&2; exit 2; }
tag=$1
dir=rc/$tag
post=signoff/$tag
for path in "$dir" "$post" runs/h2_eco_r"$tag" eco/r"$tag".* eco/state_r"$tag".json \
            signoff/logs/"$tag".* signoff/logs/"${tag}_sta".*; do
    if [[ -e $path || -L $path ]]; then echo "already exists: $path" >&2; exit 1; fi
done
if [[ $PPA == h2c ]]; then
    : "${RC_IN_ODB:?use h2c_rc1.sh or specify all RC inputs}" "${RC_IN_STATE:?}" "${RC_IN_STA:?}" "${RC_IN_NL:?}"
fi
mkdir -p rc
mkdir "$dir"
# Inputs default to signoff so1 (eco round 8). A later round sets all four (paths relative to the impl directory), e.g. rc2:
# RC_IN_ODB=inputs/rc1a2_route_frozen.odb RC_IN_STATE=runs/h2_eco_rrc1a2/01-openroad-detailedrouting/state_out.json
# RC_IN_NL=signoff/rc1/runs/rc1/<n>-openroad-fillinsertion/$top.nl.v RC_IN_STA=signoff/rc1/runs/rc1_sta/<n>-openroad-staprepnr
frozen=${RC_IN_ODB:-inputs/k5r_so1_frozen.odb}
sta=${RC_IN_STA:-signoff/so1/runs/so1_sta/1-openroad-staprepnr}
nl=${RC_IN_NL:-signoff/so1/runs/so1/1-openroad-fillinsertion/$top.nl.v}
lib=("$root"/pdk/ciel/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib)
[[ ${#lib[@]} == 1 && -s ${lib[0]} ]] || { echo "expected one TT library" >&2; exit 1; }
state() { python3 "$src/rc_state_h2.py" "$1" "$tag" "${@:2}"; }
state prepare "$frozen" "${RC_IN_STATE:-runs/h2_eco_r8/01-openroad-detailedrouting/state_out.json}" \
    config_route.json "$nl" "${lib[0]}" "$sta"/{nom,min,max}_tt_025C_1v80/{checks,min,violator_list}.rpt

dock() {
    docker run --rm --name "fv2$PPA-$tag-$stage" --user "$(id -u):$(id -g)" --memory=8000m --cpus=8 \
        -v "$root:/work" -v "$src:/rc:ro" -w "$wd" -e PYTHONDONTWRITEBYTECODE=1 \
        -e WD="$wd" -e RC_PLAN_TCL="$wd/$dir/plan.tcl" -e RC_TAG="$tag" "$@"
}
odb() {
    dock -e RC_MODE="$1" -e RC_IN="$2" -e RC_OUT="$3" -e RC_DIRTY="$dir/dirty_nets.txt" \
        -e RC_REPORT="$dir/reports.json" "$image" openroad -exit -no_splash -python /rc/rc_odb_h2.py
}
ll() {
    local name=$1
    shift
    dock "$image" python3 "$@" --pdk-root /work/pdk --pdk sky130A --scl sky130_fd_sc_hd \
        --with-initial-state "$wd/$dir/$name.json" --run-tag "$name" "$wd/$dir/config_$name.json"
}
one() { [[ $# == 1 && -d $1 ]] && echo "$1"; }

next inventory
python3 "$src/rc_inventory_h2.py" "$sta" "$nl" "$dir/reports.json"
next physical
odb inventory "$frozen" "$dir/inventory.json" > "$dir/inventory.log" 2>&1
next plan
python3 "$src/rc_plan_h2.py" "$dir/inventory.json" "${lib[0]}" "$dir/plan"
next A
ll repair /rc/rc_cli_h2.py > "$dir/repair.log" 2>&1
a=$(one "$dir"/runs/repair/*-openroad-repairdesignpostgrt)
[[ -s $a/dirty_nets.txt ]]
cp "$a/dirty_nets.txt" "$dir/"
next B
odb strip "$a/$top.odb" "$dir/grt.odb" > "$dir/strip.log" 2>&1
next C
state grt "$a/state_out.json"
ll grt -m librelane > "$dir/grt.log" 2>&1
g=$(one "$dir"/runs/grt/*-openroad-globalrouting)
next C1
odb clock "$dir/grt.odb" "$dir/clock.odb" > "$dir/clock.log" 2>&1
upper=
if [[ -e $dir/clock.odb ]]; then
    next C2
    ll clock -m librelane > "$dir/grtclk.log" 2>&1
    c=$(one "$dir"/runs/clock/*-openroad-globalrouting)
    upper=$c/$top.odb
fi
next D
dock -e RC_PARTIAL="$a/$top.odb" -e RC_GLOBAL="$g/$top.odb" -e RC_GLOBAL_CLOCK="$upper" \
    -e RC_DIRTY="$dir/dirty_nets.txt" -e RC_OUT="$dir/reguide.odb" "$image" \
    openroad -exit -no_splash -python /rc/rc_guides_h2.py > "$dir/guides.log" 2>&1
next E
# A already cleared every dirty wire. Do not clear retained wires or insert diodes.
: > "$dir/empty.txt"
bash "$src/../eco/run_eco_h2.sh" "$impl" "$tag" "$dir/reguide.odb" "$dir/empty.txt" 64 0
next route_check
e=$(one runs/h2_eco_r"$tag"/*-openroad-detailedrouting)
state route "$e/eco_result.json" "$e/state_out.json" "$e/$top.odb"
next post_prep
python3 "$so/prepare_post.py" "$impl" "$e/state_out.json" "$wd/$e/$top.odb" "$tag"
next post
bash "$so/run_flow.sh" "$impl" "$tag" "$post/config_post.json" "$post/state_post.json" /so/plain_cli.py 8000m 4
next sdc
fill=$(one "$post"/runs/"$tag"/*-openroad-fillinsertion)
mkdir "$post/sdc"
python3 "$so/gen_signoff_sdc.py" "$fill/$top.nl.v" "$post/sdc" > "$dir/sdc.log" 2>&1
next sta_prep
python3 "$so/prepare_lvs_sta.py" "$impl" "$tag" --stage sta-ir
next sta
bash "$so/run_flow.sh" "$impl" "${tag}_sta" "$post/config_sta3.json" "$post/state_sta.json" /work/h1ref/sta310_cli.py 6000m 2
next hash
state finish "$dir"/{inventory.json,plan.json,plan.tcl,dirty_nets.txt,reguide.odb} "$a/$top.odb" \
    "$e"/{state_out.json,eco_result.json,"$top.odb"} "$fill/$top.nl.v" \
    "$post"/runs/{"$tag","${tag}_sta"}/final/metrics.json
next metrics
state check
