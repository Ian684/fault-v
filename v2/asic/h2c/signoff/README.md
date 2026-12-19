# H2C core signoff attempt 1

Run from the repository root in the Linux environment **after the route has stopped** and memory is available.

```bash
FV2_PPA=h2c FV2_TOP=fault_v_h2c_top bash v2/asic/h2c/signoff/h2c_so1.sh
```

Use the same absolute `FV2_ASIC_ROOT` as routing (default `$HOME/fv2_asic`). The implementation is `ppa/h2c/h2c_c4j`. It must have its route config, the completed DRT step, shared PDK, macros, H1 STA files and signoff assets described in [PORTING_NOTES.md](PORTING_NOTES.md). The route may have stopped later in stream-out. Do not launch a second job with overlapping container names.

**This is a metric screen.** The H2C SDC lacks Wishbone input delays. Review both UART chains, synchronous I/O budgets and all open checks before relying on a verdict.

The script freezes the route input, tries one diode-only round and stops on residual violations. It does not start the H2 plateau watcher. For zero DRC with residual antennas, inspect the reports before trying another round, for example

```bash
export FV2_PPA=h2c FV2_TOP=fault_v_h2c_top
bash v2/asic/h2/flow/eco/eco_ant.sh h2c_c4j 1 2 7000m
bash v2/asic/h2c/signoff/h2c_so1.sh 2
```

A round argument skips the initial repair. Use a clean, successful round. If DRC remains, select repairs from this route's reports first. Never copy k5 clear lists. Existing freezes and signoff tags are protected. Check `eco/r1.log`, `signoff/logs/so1_chain.log` and `signoff/so1/verdict.json` under the implementation.

## Exact sequence in h2c_so1.sh

```bash
#!/usr/bin/env bash
# From the repo root, after routing has stopped. Optional argument selects an existing clean ECO round.
set -euo pipefail
export FV2_PPA=h2c FV2_TOP=fault_v_h2c_top
export FV2_ASIC_ROOT=${FV2_ASIC_ROOT:-$HOME/fv2_asic}
H=$(cd "$(dirname "$0")/../../h2" && pwd)
S=$H/signoff
impl=h2c_c4j
tag=so1
I=$FV2_ASIC_ROOT/ppa/$FV2_PPA/$impl
WD=/work/ppa/$FV2_PPA/$impl
cd "$I"
echo "H2C metric screen only. Review PORTING_NOTES.md, especially Wishbone timing."
[[ ! -e signoff/$tag && ! -e signoff/logs/$tag.exit ]] || { echo "$tag already used"; exit 1; }

freeze() {
    local src=$1 dst=$2
    [[ -s "$src" && ! -e "$dst" ]] || { echo "Cannot freeze $src to $dst"; exit 1; }
    cp -n "$src" "$dst"
    cmp "$src" "$dst"
    sha256sum "$src" "$dst"
}

mkdir -p inputs eco
if (( $# == 0 )); then
    route=(runs/h2_route/*-openroad-detailedrouting)
    [[ ${#route[@]} == 1 && -f ${route[0]}/state_out.json &&
       -f ${route[0]}/$FV2_TOP.drc && ! -s ${route[0]}/$FV2_TOP.drc ]] ||
        { echo "Need one completed DRT step with an empty DRC report"; exit 1; }
    input=inputs/h2c_c4j_drt0_frozen.odb
    freeze "${route[0]}/$FV2_TOP.odb" "$input"
    : > eco/clear_none.txt
    ECO_ROUTE_RUN=h2_route ECO_ANT_MODE=diode_only ECO_ANT_MARGIN=0 FV2_MEM=7000m \
        bash "$H/flow/eco/run_eco_h2.sh" "$impl" 1 "$input" eco/clear_none.txt 64 1
    round=1
else
    [[ $# == 1 && $1 =~ ^[1-9][0-9]*$ ]] || { echo "Expected one ECO round number"; exit 2; }
    round=$1
fi

eco=(runs/h2_eco_r"$round"/*-openroad-detailedrouting)
[[ ${#eco[@]} == 1 && -f ${eco[0]}/state_out.json && $(cat "eco/r$round.exit") == 0 ]] ||
    { echo "Need a successful ECO round $round"; exit 1; }
D=${eco[0]}
python3 - "$D/eco_result.json" <<'PY'
import json, sys
result = json.load(open(sys.argv[1]))
for key in ('native_DRC', 'antenna_nets'):
    if type(result.get(key)) not in (float, int) or result[key] != 0:
        raise SystemExit(f"Unclean ECO ({key}). Inspect the reports before another round.")
PY
frozen=inputs/h2c_c4j_so1_frozen.odb
freeze "$D/$FV2_TOP.odb" "$frozen"
python3 "$S/prepare_post.py" "$impl" "$I/$D/state_out.json" "$WD/$frozen" "$tag"
nice -n 10 bash "$S/run_flow.sh" "$impl" "$tag" "signoff/$tag/config_post.json" \
    "signoff/$tag/state_post.json" /so/plain_cli.py 9000m 4
bash "$S/run_signoff.sh" "$impl" "$tag"
```
