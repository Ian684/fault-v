#!/usr/bin/env bash
# P5 H2C core (fault_v_h2c_top) physical implementation: v2/asic/h2/flow/run_h2.sh unchanged except paths, the design
# name (patched into the stage configs), the pin order (adds trap_seen / trap_cause) and the container name.
# Usage (WSL): bash run_h2.sh <impl> <stage>   impl = directory name under $R/ppa/h2 (created by setup)
#              bash run_h2.sh <impl> setup <synth_tag> <col_pitch> <row_pitch>
#              bash run_h2.sh <impl> upto_grt | <stage>
set -euo pipefail
V2F=$(cd "$(dirname "$0")" && pwd); H2F=$(cd "$V2F/../../h2/flow" && pwd); R=${FV2_ASIC_ROOT:-$HOME/fv2_asic}
impl=$1; stage=$2; I=$R/ppa/h2c/$impl; WD=/work/ppa/h2c/$impl
image='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
if [ "$stage" = setup ]; then
    synth=$3; [ -e "$I" ] && { echo "$I exists"; exit 1; }
    mkdir -p "$I/inputs" "$I/logs" "$I/reports"
    cp "$H2F"/anchor_inputs_h2.py "$H2F"/prepare_clock_rules.py "$H2F"/prepare_drt_resume.py "$I/"; cp -r "$H2F/scripts" "$I/"
    cp "$V2F/pin_order.cfg" "$I/inputs/"; cp "$V2F/../synth/constraints.sdc" "$I/inputs/constraints.sdc"
    nl=/work/design_h2c/mapped_top_$synth.v; [ -f "$R/design_h2c/mapped_top_$synth.v" ]
    hj=$(cd "$R/design_h2c" && ls runs/"$synth"/final/json_h/*.h.json 2>/dev/null | head -1 || true)
    [ -n "$hj" ] && cp "$R/design_h2c/$hj" "$I/inputs/top.h.json"
    python3 "$H2F/make_configs_h2.py" "$WD" "$nl" "$4" "$5" "$I" && python3 - "$I" <<'PY'
import json, sys, pathlib
for p in pathlib.Path(sys.argv[1]).glob("config_*.json"):
    c = json.loads(p.read_text()); c["DESIGN_NAME"] = "fault_v_h2c_top"; p.write_text(json.dumps(c, indent=2) + "\n")
PY
    printf '%s\n' "$nl" > "$I/inputs/netlist_path"
    (cd "$I" && sha256sum config_*.json inputs/* *.py scripts/* "$R/design_h2c/mapped_top_$synth.v" > inputs/identity.sha256)
    exit 0
fi
cd "$I"
if [ "$stage" = upto_grt ]; then
    for s in floorplan anchor place late rules grt; do bash "$0" "$impl" "$s" || exit $?; done; exit 0
fi
dock() { docker run --rm --name "fv2h2c-$impl-$stage" --user "$(id -u):$(id -g)" --memory=${FV2_MEM:-6000m} --cpus=8 \
         -e WD="$WD" -v "$R:/work" -w "$WD" "$image" "$@"; }
ll() { dock python3 -m librelane --pdk-root /work/pdk --pdk sky130A --scl sky130_fd_sc_hd "$@"; }
state_of() {
    WD="$WD" python3 - "$1" "$2" <<'PY'
import json, sys, pathlib, os
run, out = pathlib.Path('runs') / sys.argv[1] / 'final', sys.argv[2]
st = {'metrics': json.loads((run / 'metrics.json').read_text())}
for k in ['odb', 'def', 'nl', 'pnl', 'sdc', 'json_h', 'vh']:
    files = sorted((run / k).glob('*')) if (run / k).exists() else []
    if files:
        assert len(files) == 1, (k, files)
        st[k] = os.environ['WD'] + '/' + files[0].as_posix()
pathlib.Path(out).write_text(json.dumps(st, indent=2) + '\n')
PY
}
set_odb() {
    if [ ! -s "$2" ]; then echo "missing handoff ODB: $2" >&2; return 1; fi
    WD="$WD" python3 - "$@" <<'PY'
import json, sys, os
p, odb, drop = sys.argv[1], sys.argv[2], sys.argv[3:]
s = json.load(open(p)); s['odb'] = os.environ['WD'] + '/' + odb
for k in drop: s.pop(k, None)
json.dump(s, open(p, 'w'), indent=2)
PY
}
case "$stage" in
floorplan) prev=; outputs=(state_floorplan.json runs/h2_floorplan) ;;
anchor) prev=floorplan; outputs=(state_place.json inputs/anchored_floorplan.odb) ;;
place) prev=anchor; outputs=(runs/h2_place) ;;
late) prev=place; outputs=(state_late.json runs/h2_late) ;;
rules) prev=late; outputs=(state_route.json inputs/standard_clock_rules.odb) ;;
grt) prev=rules; outputs=(runs/h2_grt) ;;
route)
    prev=rules; outputs=(runs/h2_route)
    # run_route_variant.sh explicitly imports an existing route state.
    if [ -f inputs/variant.txt ] && [ -s state_route.json ]; then prev=; fi ;;
*) echo "unknown stage $stage"; exit 2 ;;
esac
for output in "logs/$stage.exit" "${outputs[@]}"; do
    if [ -e "$output" ] || [ -L "$output" ]; then
        echo "stage $stage refuses existing output: $output" >&2
        exit 1
    fi
done
if [ -n "$prev" ]; then
    status=$(cat "logs/$prev.exit" 2>/dev/null) || status=missing
    if [ "$status" != 0 ]; then
        echo "stage $stage requires successful $prev (exit: $status)" >&2
        exit 1
    fi
fi
nl=$(cat inputs/netlist_path)
set +e
case "$stage" in
floorplan)
    if [ -f inputs/top.h.json ]; then printf '{"nl": "%s", "json_h": "%s/inputs/top.h.json", "metrics": {}}\n' "$nl" "$WD" > state_floorplan.json
    else printf '{"nl": "%s", "metrics": {}}\n' "$nl" > state_floorplan.json; fi &&
    ll --with-initial-state "$WD/state_floorplan.json" --run-tag h2_floorplan config_floorplan.json > logs/floorplan.log 2>&1 ;;
anchor)
    odb_in="$(ls runs/h2_floorplan/final/odb/*.odb)" &&
    dock openroad -exit -python anchor_inputs_h2.py "$WD/$odb_in" > logs/anchor.log 2>&1 &&
    state_of h2_floorplan state_place.json &&
    set_odb state_place.json inputs/anchored_floorplan.odb def nl pnl vh ;;
place)
    ll --with-initial-state "$WD/state_place.json" --from OpenROAD.GlobalPlacement --to OpenROAD.STAMidPNR-2 \
       --run-tag h2_place config_place.json > logs/place.log 2>&1 ;;
late)
    state_of h2_place state_late.json &&
    ll --with-initial-state "$WD/state_late.json" --run-tag h2_late config_late.json > logs/late.log 2>&1 ;;
rules)
    odb_in="$(ls runs/h2_late/final/odb/*.odb)" &&
    dock openroad -exit -python prepare_clock_rules.py "$WD/$odb_in" > logs/rules.log 2>&1 &&
    state_of h2_late state_route.json &&
    set_odb state_route.json inputs/standard_clock_rules.odb def ;;
grt)
    ll --with-initial-state "$WD/state_route.json" --from OpenROAD.GlobalRouting --to OpenROAD.GlobalRouting \
       --run-tag h2_grt config_route.json > logs/grt.log 2>&1 ;;
route)
    ll --with-initial-state "$WD/state_route.json" --from OpenROAD.GlobalRouting \
       --run-tag h2_route config_route.json > logs/route.log 2>&1 ;;
esac
rc=$?
printf '%s\n' "$rc" > "logs/$stage.exit" || { [ "$rc" -ne 0 ] && exit "$rc"; exit 1; }
echo "stage $stage exit=$rc"
exit $rc
