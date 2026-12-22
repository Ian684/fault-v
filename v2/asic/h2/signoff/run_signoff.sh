#!/usr/bin/env bash
# G9 H2 signoff chain after the post run (H1 run_signoff_b.sh steps 2-3):
#   sdc   gen_signoff_sdc.py on the filled netlist (reviewed SDC + timing_extra, endpoints found structurally); env SDC_GEN: another one
#   sta   3-RC STA (nom/min/max SPEF) with OpenSTA 3.1 (h1ref/sta310_cli.py), H1 config
#   lvs   core / SRAM pin-interface LVS (Magic extraction + Netgen) and the shifted-pin negative control (must fail)
#   ir    OpenROAD.IRDropReport (nom SPEF)
#   fill  native dummy fill and H1 fill screens, then the final metric verdict
# Usage (WSL): bash run_signoff.sh <impl> <tag>      (the post run signoff/<tag>/runs/<tag> must exist with exit 0)
# PARALLEL=1: started together with the post run. The fill begins as soon as the layout is streamed out, LVS runs next to STA and IR; the
# same steps, inputs and limits, 15 GB at most at a time. A failed post run fails the verdict either way.
# Progress: <impl>/signoff/logs/<tag>_chain.log; last line SIGNOFF_END ...
set -uo pipefail
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
S=$(cd "$(dirname "$0")" && pwd) || exit 1
R=${FV2_ASIC_ROOT:-$HOME/fv2_asic}
export FV2_ASIC_ROOT="$R"
impl=$1; tag=$2; I=$R/ppa/$PPA/$impl; WD=/work/ppa/$PPA/$impl
cd "$I" || exit 1
mkdir -p signoff/logs || exit 1
log=signoff/logs/${tag}_chain.log
say() { echo "$(date -Is) $*" | tee -a "$log"; }
image='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
dock() { local n=$1 mem=$2; shift 2
  docker run --rm ${FV2_PPA:+-e FV2_PPA} ${FV2_TOP:+-e FV2_TOP} --name "fv2h2-so-$tag-$n" --user "$(id -u):$(id -g)" --memory="$mem" --cpus=2 \
    -e PYTHONDONTWRITEBYTECODE=1 -v "$R:/work" -v "$S:/so:ro" -w "$WD" "$image" "$@"; }
say "start $impl $tag" || exit 1
D=signoff/$tag; X=$(mktemp -d); trap 'rm -rf "$X"' EXIT
rc() { echo "$2" > "$X/$1"; }                       # exit codes in files: the parts can run in the background
got() { cat "$X/$1" 2>/dev/null || echo skipped; }

sta_ir() {
  nl=("$D/runs/$tag/"*-openroad-fillinsertion/$TOP.nl.v)
  if [ "${#nl[@]}" -eq 1 ] && [ -f "${nl[0]}" ]; then
    (mkdir -p "$D/sdc" && python3 "${SDC_GEN:-$S/gen_signoff_sdc.py}" "${nl[0]}" "$D/sdc") \
      > "signoff/logs/${tag}_sdc.log" 2>&1; rc sdc $?
  fi
  say "sdc rc=$(got sdc)"
  [ "$(got sdc)" = 0 ] || return
  python3 "$S/prepare_lvs_sta.py" "$impl" "$tag" --stage sta-ir >> "$log" 2>&1; rc sta_prep $?
  [ "$(got sta_prep)" = 0 ] || return
  bash "$S/run_flow.sh" "$impl" "${tag}_sta" "$D/config_sta3.json" "$D/state_sta.json" /work/h1ref/sta310_cli.py 6000m 2; rc sta $?
  say "sta rc=$(got sta)"
  bash "$S/run_flow.sh" "$impl" "${tag}_ir" "$D/config_ir.json" "$D/state_ir.json" /so/plain_cli.py 8000m 2; rc ir $?
  say "ir rc=$(got ir)"
}
lvs() {
  dock view 6000m python3 /so/build_core_lvs_view.py "$WD/${gds[0]}" "$WD/$D/core_lvs.gds" \
    "$WD/$D/badpin_lvs.gds" "$WD/$D/core_lvs_view.json" > "signoff/logs/${tag}_view.log" 2>&1; rc view $?
  say "core view rc=$(got view)"
  if [ "$(got view)" = 0 ]; then
    python3 "$S/prepare_lvs_sta.py" "$impl" "$tag" --stage lvs >> "$log" 2>&1; rc lvs_prep $?
    if [ "$(got lvs_prep)" = 0 ]; then
      bash "$S/run_flow.sh" "$impl" "${tag}_lvs" "$D/config_lvs.json" "$D/state_lvs.json" /so/lvs_cli.py 8000m 2; rc lvs $?
      bash "$S/run_flow.sh" "$impl" "${tag}_lvs_bad" "$D/config_lvs.json" "$D/state_lvs_bad.json" /so/lvs_cli.py 8000m 2; rc lvs_bad $?
    fi
  fi
  say "lvs rc=$(got lvs) lvs_bad rc=$(got lvs_bad)"
}
fill() { bash "$S/fill/run_fill.sh" "$impl" "$tag"; rc fill $?; }
have_gds() { gds=("$D/runs/$tag/"*-klayout-streamout/$TOP.gds); [ "${#gds[@]}" -eq 1 ] && [ -f "${gds[0]}" ]; }

if [ "${PARALLEL:-}" = 1 ]; then
  until ls "$D/runs/$tag/"*-klayout-streamout/state_out.json > /dev/null 2>&1 || [ -e "signoff/logs/$tag.exit" ]; do sleep 2; done
  if have_gds; then fill & fi
  until [ -e "signoff/logs/$tag.exit" ]; do sleep 2; done
fi
post=$(cat "signoff/logs/$tag.exit" 2>> "$log") || post=missing
if [ "$post" = 0 ] && [ "${PARALLEL:-}" = 1 ]; then
  if have_gds; then lvs & fi
  sta_ir
elif [ "$post" = 0 ]; then
  sta_ir
  if have_gds; then lvs; fill; fi
fi
wait
say "SIGNOFF_END post=$post sdc=$(got sdc) sta_prep=$(got sta_prep) sta=$(got sta) ir=$(got ir) view=$(got view) lvs_prep=$(got lvs_prep) lvs=$(got lvs) lvs_bad=$(got lvs_bad) fill=$(got fill)"
steps=(--step post "$post"); for k in sdc sta_prep sta ir view lvs_prep lvs lvs_bad fill; do steps+=(--step "$k" "$(got $k)"); done
python3 "$S/signoff_verdict.py" "$impl" "$tag" --root "$R" "${steps[@]}"
