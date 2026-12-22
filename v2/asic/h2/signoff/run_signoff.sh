#!/usr/bin/env bash
# G9 H2 signoff chain after the post run (H1 run_signoff_b.sh steps 2-3):
#   sdc   gen_signoff_sdc.py on the filled netlist (reviewed SDC + timing_extra, endpoints found structurally); env SDC_GEN: another one
#   sta   3-RC STA (nom/min/max SPEF) with OpenSTA 3.1 (h1ref/sta310_cli.py), H1 config
#   lvs   core / SRAM pin-interface LVS (Magic extraction + Netgen) and the shifted-pin negative control (must fail)
#   ir    OpenROAD.IRDropReport (nom SPEF)
#   fill  native dummy fill and H1 fill screens, then the final metric verdict
# Usage (WSL): bash run_signoff.sh <impl> <tag>      (the post run signoff/<tag>/runs/<tag> must exist with exit 0)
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
post=$(cat "signoff/logs/$tag.exit" 2>> "$log") || post=missing
sdc=skipped; sta_prep=skipped; sta=skipped; ir=skipped
view=skipped; lvs_prep=skipped; lvs=skipped; bad=skipped; fill=skipped
D=signoff/$tag
if [ "$post" = 0 ]; then
  nl=("$D/runs/$tag/"*-openroad-fillinsertion/$TOP.nl.v)
  if [ "${#nl[@]}" -eq 1 ] && [ -f "${nl[0]}" ]; then
    (mkdir -p "$D/sdc" && python3 "${SDC_GEN:-$S/gen_signoff_sdc.py}" "${nl[0]}" "$D/sdc") \
      > "signoff/logs/${tag}_sdc.log" 2>&1; sdc=$?
  fi
  say "sdc rc=$sdc"
  if [ "$sdc" = 0 ]; then
    python3 "$S/prepare_lvs_sta.py" "$impl" "$tag" --stage sta-ir >> "$log" 2>&1; sta_prep=$?
    if [ "$sta_prep" = 0 ]; then
      bash "$S/run_flow.sh" "$impl" "${tag}_sta" "$D/config_sta3.json" "$D/state_sta.json" /work/h1ref/sta310_cli.py 6000m 2; sta=$?
      say "sta rc=$sta"
      bash "$S/run_flow.sh" "$impl" "${tag}_ir" "$D/config_ir.json" "$D/state_ir.json" /so/plain_cli.py 8000m 2; ir=$?
      say "ir rc=$ir"
    fi
  fi

  gds=("$D/runs/$tag/"*-klayout-streamout/$TOP.gds)
  if [ "${#gds[@]}" -eq 1 ] && [ -f "${gds[0]}" ]; then
    dock view 6000m python3 /so/build_core_lvs_view.py "$WD/${gds[0]}" "$WD/$D/core_lvs.gds" \
      "$WD/$D/badpin_lvs.gds" "$WD/$D/core_lvs_view.json" > "signoff/logs/${tag}_view.log" 2>&1; view=$?
    say "core view rc=$view"
    if [ "$view" = 0 ]; then
      python3 "$S/prepare_lvs_sta.py" "$impl" "$tag" --stage lvs >> "$log" 2>&1; lvs_prep=$?
      if [ "$lvs_prep" = 0 ]; then
        bash "$S/run_flow.sh" "$impl" "${tag}_lvs" "$D/config_lvs.json" "$D/state_lvs.json" /so/lvs_cli.py 8000m 2; lvs=$?
        bash "$S/run_flow.sh" "$impl" "${tag}_lvs_bad" "$D/config_lvs.json" "$D/state_lvs_bad.json" /so/lvs_cli.py 8000m 2; bad=$?
      fi
    fi
    say "lvs rc=$lvs lvs_bad rc=$bad"
    bash "$S/fill/run_fill.sh" "$impl" "$tag"; fill=$?
  fi
fi
say "SIGNOFF_END post=$post sdc=$sdc sta_prep=$sta_prep sta=$sta ir=$ir view=$view lvs_prep=$lvs_prep lvs=$lvs lvs_bad=$bad fill=$fill"
exec python3 "$S/signoff_verdict.py" "$impl" "$tag" --root "$R" \
  --step post "$post" --step sdc "$sdc" --step sta_prep "$sta_prep" --step sta "$sta" --step ir "$ir" \
  --step view "$view" --step lvs_prep "$lvs_prep" --step lvs "$lvs" --step lvs_bad "$bad" --step fill "$fill"
