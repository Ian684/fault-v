#!/usr/bin/env bash
# H2 manual repair round, same mechanism as W24 H1 eco/run_eco_b.sh (eco_cli.py + drt_eco.tcl): clear the wires of
# the listed nets in a frozen detailed-routing checkpoint, then run a bounded native detailed route.
# Env ECO_ANT_MARGIN overrides DRT_ANTENNA_REPAIR_MARGIN for the diode repair.
# Usage (WSL): bash run_eco_h2.sh <impl> <round> <input odb rel. to impl> <clear list rel. to impl> <iterations> [antenna 0|1]
set -euo pipefail
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
V2F=$(cd "$(dirname "$0")/.." && pwd); R=${FV2_ASIC_ROOT:-$HOME/fv2_asic}
impl=$1; round=$2; odb=$3; clear=$4; iters=$5; ant=${6:-0}
I=$R/ppa/$PPA/$impl; WD=/work/ppa/$PPA/$impl; tag="h2_eco_r$round"
image='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
cd "$I"
{ [ -e "runs/$tag" ] || [ -e "eco/r$round.exit" ]; } && { echo "round $round already ran"; exit 1; }
[ -e "$odb" ] && [ -e "$clear" ] || { echo "missing $odb or $clear"; exit 1; }
mkdir -p eco; cp "$V2F/eco/drt_eco.tcl" "$V2F/eco/eco_cli.py" eco/
ECO_ROUTE_RUN=${ECO_ROUTE_RUN:-h2_route} python3 - "$WD" "$odb" "eco/state_r$round.json" <<'PY'
import glob, json, os, sys
if os.environ.get('FV2_TOP') and json.load(open('config_route.json'))['DESIGN_NAME'] != os.environ['FV2_TOP']:
    raise SystemExit('FV2_TOP does not match config_route.json')
src = glob.glob('runs/' + os.environ.get('ECO_ROUTE_RUN', 'h2_route') + '/*-openroad-detailedrouting/state_in.json')   # DRT step input state (ECO_ROUTE_RUN=h2b_route for run_h2b impls)
assert len(src) == 1, src
s = json.load(open(src[0])); s['odb'] = sys.argv[1] + '/' + sys.argv[2]
for k in ('def', 'gds', 'klayout_gds', 'spef'): s.pop(k, None)
json.dump(s, open(sys.argv[3], 'w'), indent=2)
PY
sha256sum "$odb" "$clear" eco/drt_eco.tcl eco/eco_cli.py config_route.json > "eco/r$round.identity.sha256"
set +e
docker run --rm --name "fv2h2-eco-r$round" --user "$(id -u):$(id -g)" --memory=${FV2_MEM:-8000m} --cpus=8 \
    -e WD="$WD" -e ECO_CLEAR_NETS="$WD/$clear" -e ECO_ITERS="$iters" -e ECO_REPAIR_ANTENNA="$ant" -e ECO_ANT_MARGIN="${ECO_ANT_MARGIN:-}" -e ECO_ANT_MODE="${ECO_ANT_MODE:-}" \
    -v "$R:/work" -w "$WD" "$image" \
    python3 eco/eco_cli.py --pdk-root /work/pdk --pdk sky130A --scl sky130_fd_sc_hd \
    --with-initial-state "$WD/eco/state_r$round.json" --from OpenROAD.DetailedRouting --to OpenROAD.DetailedRouting \
    --run-tag "$tag" config_route.json > "eco/r$round.log" 2>&1
rc=$?
printf '%s\n' "$rc" > "eco/r$round.exit"
grep -aE 'ECO_' "eco/r$round.log" | tail -5
exit $rc
