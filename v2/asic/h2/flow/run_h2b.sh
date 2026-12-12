#!/usr/bin/env bash
# G9 H2 "b" pass = H1's run_h1b.sh (W24 ppa/h1/cand_gap90x95): the post-global-route electrical/hold repair that H0 ran
# before detailed routing and that the H2 route stage skipped (found by the k5j signoff rehearsal STA on 2026-12-12:
# max RC slew 12,695 / cap 1,515 / hold -0.176 ns, 1,510 violating drivers, mostly buf_1). Same parameters as H0/H1:
# 500 um max wire length, 30 % slew/cap margin, 0.3 ns hold margin, no gate cloning.
# The new implementation reuses k5's placement (state_route.json, read-only) and k5j's route overrides
# (GRT jumper-only antenna repair, no post-DRT antenna loop).
# Usage (WSL): bash run_h2b.sh <impl> setup <base impl> '<route json overrides>'
#              bash run_h2b.sh <impl> grt | repair | route
set -uo pipefail
R=${FV2_ASIC_ROOT:-$HOME/fv2_asic}
impl=$1; stage=$2; I=$R/ppa/h2/$impl; WD=/work/ppa/h2/$impl
image='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
if [ "$stage" = setup ]; then
    (
        set -e
        B=$R/ppa/h2/$3
        [ ! -e "$I" ] || { echo "$I exists"; exit 1; }
        setup_dir=$(mktemp -d -- "$I.setup.XXXXXXXX")
        trap 'if [ -e "$setup_dir" ]; then rm -rf -- "$setup_dir"; fi' EXIT
        mkdir "$setup_dir/logs" "$setup_dir/inputs"
        cp "$B/state_route.json" "$setup_dir/"
        cp "$B/inputs/netlist_path" "$setup_dir/inputs/"
        cp -r "$B/scripts" "$setup_dir/"
        python3 - "$B" "$setup_dir" "$4" "/work/ppa/h2/$3" <<'PY'
import json, re, sys
from pathlib import Path

base, dest = map(Path, sys.argv[1:3])
config = json.loads((base / 'config_route.json').read_text())
config.update(json.loads(sys.argv[3]))
(dest / 'config_route.json').write_text(json.dumps(config, indent=2) + '\n')

# Relative entries in the inherited manifest still refer to files in the base implementation.
manifest = Path('inputs/identity.sha256')
entries = (base / manifest).read_text().splitlines()
if not entries:
    raise SystemExit(f'{base / manifest}: no checksum entries')
with (dest / manifest).open('w') as out:
    for line in entries:
        match = re.fullmatch(r'([0-9a-fA-F]{64} [ *])(.+)', line)
        if not match:
            raise SystemExit(f'{base / manifest}: malformed checksum entry: {line!r}')
        prefix, name = match.groups()
        if not name.startswith('/'):
            name = f'{sys.argv[4]}/{name}'
        out.write(prefix + name + '\n')
PY
        echo "base=$3 overrides=$4 (h2b pass: grt -> repair -> route)" > "$setup_dir/inputs/variant.txt"
        (
            cd "$setup_dir"
            sha256sum config_route.json state_route.json inputs/netlist_path
            find scripts -type f -exec sha256sum {} +
        ) >> "$setup_dir/inputs/identity.sha256"
        mv -Tn -- "$setup_dir" "$I"
        [ ! -e "$setup_dir" ] || { echo "$I exists"; exit 1; }
    )
    exit $?
fi
cd "$I" || exit 2
[ -e "logs/b_$stage.exit" ] && { echo "stage $stage already ran"; exit 1; }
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
assert 'odb' in st
pathlib.Path(out).write_text(json.dumps(st, indent=2) + '\n')
PY
}
ll() { docker run --rm --name "fv2h2-$impl-b$stage" --user "$(id -u):$(id -g)" --memory=${FV2_MEM:-7000m} --cpus=8 -e WD="$WD" \
       -v "$R:/work" -w "$WD" "$image" python3 -m librelane --pdk-root /work/pdk --pdk sky130A --scl sky130_fd_sc_hd "$@"; }
case "$stage" in
grt)
    ll --with-initial-state "$WD/state_route.json" --from OpenROAD.GlobalRouting --to OpenROAD.GlobalRouting \
       --run-tag h2_grt config_route.json > logs/b_grt.log 2>&1 ;;
repair)
    state_of h2_grt state_b_repair.json || exit 3
    mkdir -p scripts
    printf '%s\n' 'set_propagated_clock [all_clocks]' \
      'estimate_parasitics -global_routing -spef_file $::env(STEP_DIR)/estimated_global.spef' > scripts/export_global.tcl
    WD="$WD" python3 - <<'PY' || exit 3
import json, os
c = json.load(open('config_route.json'))            # same GRT settings the route uses
c['meta'] = {'version': 2, 'flow': ['OpenROAD.RepairDesignPostGRT', 'OpenROAD.ResizerTimingPostGRT', 'OpenROAD.STAMidPNR']}
c.update(GRT_DESIGN_REPAIR_MAX_WIRE_LENGTH=500, GRT_DESIGN_REPAIR_MAX_SLEW_PCT=30, GRT_DESIGN_REPAIR_MAX_CAP_PCT=30,
         GRT_RESIZER_HOLD_SLACK_MARGIN=0.3, GRT_RESIZER_SETUP_GATE_CLONING=False, PL_OPTIMIZE_MIRRORING=False,
         STA_EXTRA_CORNER_TCL_FILE=os.environ['WD'] + '/scripts/export_global.tcl')
json.dump(c, open('config_b_repair.json', 'w'), indent=2)
PY
    ll --with-initial-state "$WD/state_b_repair.json" --run-tag h2b_repair config_b_repair.json > logs/b_repair.log 2>&1 ;;
route)
    if [ ! -f logs/b_repair.exit ] || [ "$(cat logs/b_repair.exit)" != 0 ]; then
        echo "route requires logs/b_repair.exit to contain 0"
        exit 3
    fi
    state_of h2b_repair state_b_route.json || exit 3
    ll --with-initial-state "$WD/state_b_route.json" --from OpenROAD.GlobalRouting --to OpenROAD.DetailedRouting \
       --run-tag h2b_route config_route.json > logs/b_route.log 2>&1 ;;
*) echo "unknown stage $stage"; exit 2 ;;
esac
rc=$?
printf '%s\n' "$rc" > "logs/b_$stage.exit"
echo "stage $stage exit=$rc"
exit $rc
