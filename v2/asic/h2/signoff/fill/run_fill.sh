#!/usr/bin/env bash
# G9 dummy fill + fill gates for an H2 implementation: H1's W25 closure step 4 (W24 ppa/h1/cand_gap90x95/closure_c/
# run_h1_closure.sh), same scripts (copied here; check_full_fom_h2.py and ../check_sliding_density_h2.py read the die from
# the GDS prBoundary instead of the H0 extent), same controls (W24 week25_closure/controls, copied to signoff_assets).
# Input: the KLayout stream-out of signoff/<tag> (LibreLane FillInsertion adds filler cells only, no dummy metal/FOM).
# Usage (WSL): bash run_fill.sh <impl> <tag>     Progress: <impl>/signoff/<tag>/fill/chain.log, last line FILL_END ...
# Env FILL_TECH selects the Magic tech under signoff_assets (default H1's sky130A-GDS-dense-FOM-b.tech; mk_tech_c.sh makes -c).
# BEOL_DECK selects the interaction DRC deck there (default as in H1; mk_beol_deck.sh makes -_wp, exact for LI crossing the core marker).
# FILL_CPUS, BEOL_CPUS, BEOL_MEM: resources only. A fill that misses a density limit is corrected once by repair_density.py and
# measured again; the reports in fill/reports are those of the final fill (sliding_density_before.json: before the correction).
# Fill outside the die (only a Caravel wrapper has shapes there, its supply rings) is removed first by clip_fill.py: reports/die_clip.json.
# FILL_ONLY=beol repeats only the interaction DRC, on a fill whose other screens are finished. FILL_ONLY=density starts again at the
# density correction, on the FOM and LI repairs of the last run.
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
dock() { local n=$1 m=$2; shift 2; docker run --rm ${FV2_PPA:+-e FV2_PPA} ${FV2_TOP:+-e FV2_TOP} --name "fv2h2-fill-$n" --user "$(id -u):$(id -g)" --memory="$m" --cpus="${CPUS:-2}" -e JOBS="${CPUS:-1}" \
         -e PYTHONDONTWRITEBYTECODE=1 -e FILL_TECH_FILE=/work/signoff_assets/${FILL_TECH:-sky130A-GDS-dense-FOM-b.tech} \
         -v "$R:/work" -v "$H:/so:ro" -w "$F" "$image" "$@"; }
for f in sky130A-GDS-dense-FOM-b.tech sky130_fill_interaction_tiled.drc; do  # the -c tech and the -_wp deck are derived from these
    [ -e "$A/$f" ] || cp "$C/$f" "$A/$f"
done
GDS=$W/runs/$tag/2-klayout-streamout/$TOP.gds; DEF=$W/runs/$tag/1-openroad-fillinsertion/$TOP.def
source=$(sha256sum < "$R/${GDS#/work/}")
source=${source%% *}
say "start $impl $tag source_sha256=$source tech=${FILL_TECH:-sky130A-GDS-dense-FOM-b.tech} beol=${BEOL_DECK:-sky130_fill_interaction_tiled.drc}"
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

dock_beol() { CPUS=${BEOL_CPUS:-} dock beol "${BEOL_MEM:-7000m}" klayout -b -r "/work/signoff_assets/${BEOL_DECK:-sky130_fill_interaction_tiled.drc}" \
    -rd "input=$F/final_fill/filled.gds.gz" -rd top_cell=${TOP} ${BEOL_CPUS:+-rd thr=$BEOL_CPUS} \
    -rd "report=$F/reports/fill_beol.rdb" > "$O/fill_beol.log" 2>&1; }
if [ "${FILL_ONLY:-}" = beol ]; then
    "$reuse" || { say "the fill is not from this layout and tech"; exit 1; }
    for f in sliding_density dummy_grid fom_geometry; do
        [ "$O/reports/$f.json" -nt "$native/fill_repaired.gds.gz" ] || { say "reports/$f.json is not from this fill"; exit 1; }
    done
    if [ -e "$O/reports/fill_beol.rdb" ]; then
        archive=$(mktemp -d "$O/previous.$(date -u +%Y%m%dT%H%M%SZ).XXXXXXXX"); mv "$O/reports/fill_beol.rdb" "$archive/"
    fi
    gen=kept; screens=''; say "fill and its other screens kept, interaction DRC only"
else
if [ "${FILL_ONLY:-}" = density ]; then
    "$reuse" || { say "the fill is not from this layout and tech"; exit 1; }
    python3 -c 'import hashlib, json, sys
fill = hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest()
raise SystemExit(not json.load(open(sys.argv[2]))["output_fill_sha256"] == json.load(open(sys.argv[3]))["fill_sha256"] == fill)' \
        "$native/fill_before_density.gds.gz" "$O/reports/li_repair.json" "$O/reports/sliding_density_before.json" ||
        { say "fill_before_density.gds.gz and its reports do not belong together"; exit 1; }
    archive=$(mktemp -d "$O/previous.$(date -u +%Y%m%dT%H%M%SZ).XXXXXXXX")
    cp "$O/reports/"{fom_repair,li_repair,sliding_density_before}.json "$archive/"
    for f in density_repair.json sliding_density.json dummy_grid.json fom_geometry.json fill_beol.rdb; do
        [ ! -e "$O/reports/$f" ] || mv "$O/reports/$f" "$archive/"
    done
    for f in fill_repaired canonical_fill filled; do [ ! -e "$native/$f.gds.gz" ] || mv "$native/$f.gds.gz" "$archive/"; done
elif [ -e "$native" ] || [ -e "$O/reports" ]; then
    archive=$(mktemp -d "$O/previous.$(date -u +%Y%m%dT%H%M%SZ).XXXXXXXX")
    if "$reuse"; then
        # Re-run the screens from the reusable native pattern with fresh derived outputs.
        for f in inside fom_repaired fill_before_density fill_repaired canonical_fill filled; do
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
CPUS=${FILL_CPUS:-} dock chk 8000m bash -ec '
[ -e reports/sliding_density_before.json ] || {
python3 /so/fill/clip_fill.py "$1" final_fill/'"${TOP}"'_fill_pattern.gds.gz final_fill/inside.gds.gz reports/die_clip.json
python3 /so/fill/repair_fom_fill.py "$1" final_fill/inside.gds.gz final_fill/fom_repaired.gds.gz reports/fom_repair.json
python3 /so/fill/repair_li_fill.py "$1" final_fill/fom_repaired.gds.gz final_fill/fill_repaired.gds.gz reports/li_repair.json
}
[ ! -e reports/sliding_density_before.json ] && python3 /so/check_sliding_density_h2.py "$1" final_fill/fill_repaired.gds.gz reports/sliding_density.json "$2" || {
    [ -e reports/sliding_density_before.json ] || {
        mv final_fill/fill_repaired.gds.gz final_fill/fill_before_density.gds.gz
        mv reports/sliding_density.json reports/sliding_density_before.json
    }
    python3 /so/fill/repair_density.py "$1" final_fill/fill_before_density.gds.gz reports/sliding_density_before.json final_fill/fill_repaired.gds.gz reports/density_repair.json || {
        echo "density repair rc=$?"; cp final_fill/fill_before_density.gds.gz final_fill/fill_repaired.gds.gz; }
}
python3 /so/fill/canonicalize_fill.py final_fill/fill_repaired.gds.gz final_fill/canonical_fill.gds.gz
python3 /so/fill/compose_fill.py "$1" final_fill/canonical_fill.gds.gz final_fill/filled.gds.gz
' _ "$GDS" "$DEF" > "$O/fill_checks.log" 2>&1 || { chk=$?; exit "$chk"; }
# The screens of the final fill do not depend on each other. A density FAIL (exit 1) is left to the reports step below.
CPUS=${FILL_CPUS:-} dock scr 8000m bash -c '
[ -e reports/sliding_density.json ] || python3 /so/check_sliding_density_h2.py "$1" final_fill/fill_repaired.gds.gz reports/sliding_density.json "$2" || echo "density rc=$?" &
python3 /so/fill/check_dummy_grid.py final_fill/fill_repaired.gds.gz reports/dummy_grid.json & grid=$!
python3 /so/fill/check_full_fom_h2.py "$1" final_fill/fill_repaired.gds.gz reports/fom_geometry.json & fom=$!
r=0; wait $grid || r=$?; wait $fom || r=$?; wait; exit $r
' _ "$GDS" "$DEF" > "$O/fill_screens.log" 2>&1 & screens=$!
fi
dock_beol & drc=$!
chk=0; beol=0; [ -z "$screens" ] || wait "$screens" || chk=$?; wait "$drc" || beol=$?
[ "$chk$beol" = 00 ] || exit 1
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
