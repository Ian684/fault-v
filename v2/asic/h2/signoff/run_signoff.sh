#!/usr/bin/env bash
# G9 H2 signoff chain after the post run (H1 run_signoff_b.sh steps 2-3):
#   sdc   gen_signoff_sdc.py on the filled netlist (reviewed SDC + timing_extra, endpoints found structurally)
#   sta   3-RC STA (nom/min/max SPEF) with OpenSTA 3.1 (h1ref/sta310_cli.py), H1 config
#   lvs   core / SRAM pin-interface LVS (Magic extraction + Netgen) and the shifted-pin negative control (must fail)
#   ir    OpenROAD.IRDropReport (nom SPEF); density  KLayout.Density (H1 week25_signoff steps)
# Usage (WSL): bash run_signoff.sh <impl> <tag>      (the post run signoff/<tag>/runs/<tag> must exist with exit 0)
# Progress: <impl>/signoff/logs/<tag>_chain.log; last line SIGNOFF_END ...
set -uo pipefail
S=$(cd "$(dirname "$0")" && pwd); R=${FV2_ASIC_ROOT:-$HOME/fv2_asic}
impl=$1; tag=$2; I=$R/ppa/h2/$impl; WD=/work/ppa/h2/$impl
cd "$I"; log=signoff/logs/${tag}_chain.log
say() { echo "$(date -Is) $*" | tee -a "$log"; }
image='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
dock() { local n=$1 mem=$2; shift 2
  docker run --rm --name "fv2h2-so-$tag-$n" --user "$(id -u):$(id -g)" --memory="$mem" --cpus=2 \
    -e PYTHONDONTWRITEBYTECODE=1 -v "$R:/work" -v "$S:/so:ro" -w "$WD" "$image" "$@"; }
say "start $impl $tag"
nl=$(ls signoff/$tag/runs/$tag/*-openroad-fillinsertion/fault_v_asic_top.nl.v)
mkdir -p signoff/$tag/sdc
python3 "$S/gen_signoff_sdc.py" "$nl" signoff/$tag/sdc > signoff/logs/${tag}_sdc.log 2>&1; sdc=$?
say "sdc rc=$sdc"
gds=$(ls signoff/$tag/runs/$tag/*-klayout-streamout/fault_v_asic_top.gds)
dock view 6000m python3 /so/build_core_lvs_view.py "$WD/$gds" "$WD/signoff/$tag/core_lvs.gds" \
  "$WD/signoff/$tag/badpin_lvs.gds" "$WD/signoff/$tag/core_lvs_view.json" > signoff/logs/${tag}_view.log 2>&1; view=$?
say "core view rc=$view"
sta=skipped; lvs=skipped; bad=skipped
if [ "$sdc" -eq 0 ] && [ "$view" -eq 0 ] && python3 "$S/prepare_lvs_sta.py" "$impl" "$tag" >> "$log" 2>&1; then
  bash "$S/run_flow.sh" "$impl" ${tag}_sta signoff/$tag/config_sta3.json signoff/$tag/state_sta.json /work/h1ref/sta310_cli.py 6000m 2; sta=$?
  say "sta rc=$sta"
  bash "$S/run_flow.sh" "$impl" ${tag}_lvs signoff/$tag/config_lvs.json signoff/$tag/state_lvs.json /so/lvs_cli.py 8000m 2; lvs=$?
  say "lvs rc=$lvs"
  bash "$S/run_flow.sh" "$impl" ${tag}_lvsbad signoff/$tag/config_lvs.json signoff/$tag/state_lvs_bad.json /so/lvs_cli.py 8000m 2; bad=$?
  say "lvs_bad rc=$bad"
  bash "$S/run_flow.sh" "$impl" ${tag}_ir signoff/$tag/config_ir.json signoff/$tag/state_ir.json /so/plain_cli.py 8000m 2; ir=$?
  say "ir rc=$ir"
  bash "$S/run_flow.sh" "$impl" ${tag}_density signoff/$tag/config_density.json signoff/$tag/state_density.json /so/plain_cli.py 6000m 2; den=$?
  say "density rc=$den"
fi
say "SIGNOFF_END sdc=$sdc view=$view sta=$sta lvs=$lvs lvs_bad=$bad ir=${ir:-skipped} density=${den:-skipped}"
