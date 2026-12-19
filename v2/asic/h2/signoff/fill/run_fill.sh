#!/usr/bin/env bash
# G9 dummy fill + fill gates for an H2 implementation: H1's W25 closure step 4 (W24 ppa/h1/cand_gap90x95/closure_c/
# run_h1_closure.sh), same scripts (copied here; check_full_fom_h2.py and ../check_sliding_density_h2.py read the die from
# the GDS prBoundary instead of the H0 extent), same controls (W24 week25_closure/controls, copied to signoff_assets).
# Input: the KLayout stream-out of signoff/<tag> (LibreLane FillInsertion adds filler cells only, no dummy metal/FOM).
# Usage (WSL): bash run_fill.sh <impl> <tag>     Progress: <impl>/signoff/<tag>/fill/chain.log, last line FILL_END ...
# Env FILL_TECH selects the Magic tech under signoff_assets (default H1's sky130A-GDS-dense-FOM-b.tech; mk_tech_c.sh makes -c).
set -euo pipefail
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
impl=$1; tag=$2; R=${FV2_ASIC_ROOT:-$HOME/fv2_asic}; W=/work/ppa/$PPA/$impl/signoff/$tag
image='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
H=$(cd "$(dirname "$0")/.." && pwd)
A=$R/signoff_assets; C=/mnt/e/Codex/Fault_V_W24_Transfer/work/fault-v-asic/week25_closure/controls
O=$R/${W#/work/}/fill; F=$W/fill; log=$O/chain.log
mkdir -p "$O"
say() { echo "$(date -Is) $*" >> "$log"; }
gen=skipped; chk=skipped; beol=skipped; reports=skipped
trap 'status=$?; say "FILL_END gen=$gen chk=$chk beol=$beol reports=$reports rc=$status" || exit 1; exit "$status"' EXIT
dock() { local n=$1 m=$2; shift 2; docker run --rm ${FV2_PPA:+-e FV2_PPA} ${FV2_TOP:+-e FV2_TOP} --name "fv2h2-fill-$n" --user "$(id -u):$(id -g)" --memory="$m" --cpus=2 \
         -e PYTHONDONTWRITEBYTECODE=1 -e FILL_TECH_FILE=/work/signoff_assets/${FILL_TECH:-sky130A-GDS-dense-FOM-b.tech} \
         -v "$R:/work" -v "$H:/so:ro" -w "$F" "$image" "$@"; }
for f in sky130A-GDS-dense-FOM-b.tech sky130_fill_interaction_tiled.drc; do
    [ -e "$A/$f" ] || cp "$C/$f" "$A/$f"
done
GDS=$W/runs/$tag/2-klayout-streamout/$TOP.gds; DEF=$W/runs/$tag/1-openroad-fillinsertion/$TOP.def
source=$(sha256sum < "$R/${GDS#/work/}")
source=${source%% *}
say "start $impl $tag source_sha256=$source tech=${FILL_TECH:-sky130A-GDS-dense-FOM-b.tech}"
native=$O/final_fill
reuse=false
tech=$(sha256sum < "$A/${FILL_TECH:-sky130A-GDS-dense-FOM-b.tech}"); tech=${tech%% *}
if [ -s "$native/${TOP}_fill_pattern.gds.gz" ] && python3 - "$native/generation.json" "$source" "$tech" <<'PY'
import json, math, sys
from pathlib import Path

try:
    report = json.loads(Path(sys.argv[1]).read_text())
    completed = report['completed_unix']
    valid = (type(completed) in (int, float) and math.isfinite(completed) and completed > 0
             and report['source_sha256'] == sys.argv[2] and report['generation_tech_sha256'] == sys.argv[3])
except (OSError, ValueError, KeyError, TypeError):
    valid = False
raise SystemExit(0 if valid else 1)
PY
then
    reuse=true
fi

if [ -e "$native" ] || [ -e "$O/reports" ]; then
    archive=$(mktemp -d "$O/previous.$(date -u +%Y%m%dT%H%M%SZ).XXXXXXXX")
    if "$reuse"; then
        # Re-run the screens from the reusable native pattern with fresh derived outputs.
        for f in fom_repaired fill_repaired canonical_fill filled; do
            [ ! -e "$native/$f.gds.gz" ] || mv "$native/$f.gds.gz" "$archive/"
        done
    elif [ -e "$native" ]; then
        mv "$native" "$archive/"
    fi
    [ ! -e "$O/reports" ] || mv "$O/reports" "$archive/"
fi
mkdir -p "$O/reports"
if "$reuse"; then
    gen=reused
else
    dock gen 5000m python3 /so/fill/run_native_fill.py "$GDS" "$F/final_fill" > "$O/fill_generation.log" 2>&1 ||
        { gen=$?; exit "$gen"; }
    gen=0
fi
say "fill generation rc=$gen"
dock chk 6000m bash -ec '
python3 /so/fill/repair_fom_fill.py "$1" final_fill/'"${TOP}"'_fill_pattern.gds.gz final_fill/fom_repaired.gds.gz reports/fom_repair.json
python3 /so/fill/repair_li_fill.py "$1" final_fill/fom_repaired.gds.gz final_fill/fill_repaired.gds.gz reports/li_repair.json
# a density FAIL (exit 1) must not skip the later screens; the reports step below turns it into a FAIL
python3 /so/check_sliding_density_h2.py "$1" final_fill/fill_repaired.gds.gz reports/sliding_density.json "$2" || echo "density rc=$?"
python3 /so/fill/check_dummy_grid.py final_fill/fill_repaired.gds.gz reports/dummy_grid.json
python3 /so/fill/canonicalize_fill.py final_fill/fill_repaired.gds.gz final_fill/canonical_fill.gds.gz
python3 /so/fill/compose_fill.py "$1" final_fill/canonical_fill.gds.gz final_fill/filled.gds.gz
python3 /so/fill/check_full_fom_h2.py "$1" final_fill/fill_repaired.gds.gz reports/fom_geometry.json
' _ "$GDS" "$DEF" > "$O/fill_checks.log" 2>&1 || { chk=$?; exit "$chk"; }
chk=0
dock beol "${BEOL_MEM:-7000m}" klayout -b -r /work/signoff_assets/sky130_fill_interaction_tiled.drc \
    -rd "input=$F/final_fill/filled.gds.gz" -rd top_cell=${TOP} \
    -rd "report=$F/reports/fill_beol.rdb" > "$O/fill_beol.log" 2>&1 || { beol=$?; exit "$beol"; }
beol=0
PYTHONPATH="$H" python3 -B - "$O/.." >> "$log" 2>&1 <<'PY' || { reports=$?; exit "$reports"; }
from pathlib import Path
import sys
from signoff_verdict import Verdict

verdict = Verdict(Path(sys.argv[1]))
verdict.fill()
for name, check in verdict.checks.items():
    if not check['pass']:
        print(f"{name}: {check['value']!r} must satisfy {check['rule']}")
raise SystemExit(0 if verdict.passed() else 1)
PY
reports=0
