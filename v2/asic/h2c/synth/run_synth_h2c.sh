#!/usr/bin/env bash
# H2C core-top (fault_v_h2c_top: H2 top + H2T SoC) synthesis, same two-pass recipe as v2/asic/h2/run_synth.sh.
# Usage (WSL): bash run_synth.sh <run_tag>
set -euo pipefail
V2H2=$(cd "$(dirname "$0")" && pwd); V2=$(cd "$V2H2/../../.." && pwd)
R=${FV2_ASIC_ROOT:-$HOME/fv2_asic}; D=$R/design_h2c; tag=$1
IMAGE='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
[ -e "$D/runs/$tag" ] && { echo "run $tag exists"; exit 1; }
mkdir -p "$D/scripts" "$R/logs"; rm -rf "$D/rtl" "$D/eco"
while read -r f; do mkdir -p "$D/$(dirname "$f")"; cp "$V2/$f" "$D/$f"; done < "$V2H2/sources.txt"
mkdir -p "$D/macros"; cp "$R/macros/blackbox.v" "$R/macros/sky130_sram_2kbyte_1rw1r_32x512_8.lef" "$R/macros/sky130_sram_2kbyte_1rw1r_32x512_8.gds" "$R/macros/sky130_sram_2kbyte_1rw1r_32x512_8_TT_1p8V_25C.lib" "$D/macros/"
cp "$V2H2/config.json" "$V2H2/constraints.sdc" "$D/"; cp "$V2/asic/h2/scripts"/* "$D/scripts/"; sed -i "s#design_h2/#design_h2c/#; s#fault_v_asic_top.nl.v#fault_v_h2c_top.nl.v#; s#!= 108#!= ${H2C_PORTS:-245}#; s#Expected 108#Expected ${H2C_PORTS:-245}#" "$D/scripts/eco_sram_inputs.tcl" "$D/scripts/check_eco.py"
(cd "$D" && sha256sum $(cat "$V2H2/sources.txt") macros/* config.json constraints.sdc scripts/* > "source_identity_$tag.sha256")
dock() { docker run --rm --user "$(id -u):$(id -g)" -v "$R:/work" -w /work/design_h2c "$IMAGE" "$@"; }
dock python3 scripts/sta310_cli.py --pdk-root /work/pdk --pdk sky130A --scl sky130_fd_sc_hd --to OpenROAD.STAPrePNR --run-tag "$tag" config.json > "$R/logs/h2c_$tag.log" 2>&1
python3 "$D/scripts/check_eco.py" "$D/eco"
python3 - "$D" "$tag" <<'PY'
import json, sys
from pathlib import Path
D, tag = Path(sys.argv[1]), sys.argv[2]
st = list((D / 'runs' / tag).glob('*-openroad-staprepnr/state_out.json')); assert len(st) == 1
s = json.loads(st[0].read_text()); s['nl'] = '/work/design_h2c/eco/fault_v_h2c_top.nl.v'
(D / 'eco/reload_state.json').write_text(json.dumps(s, indent=2) + '\n')
c = json.loads((D / 'config.json').read_text()); del c['STA_EXTRA_CORNER_TCL_FILE']
(D / 'config_reload.json').write_text(json.dumps(c, indent=2) + '\n')
PY
dock python3 scripts/sta310_cli.py --pdk-root /work/pdk --pdk sky130A --scl sky130_fd_sc_hd --only OpenROAD.STAPrePNR --with-initial-state /work/design_h2c/eco/reload_state.json --run-tag "${tag}_reload" config_reload.json > "$R/logs/h2c_${tag}_reload.log" 2>&1
cp "$D/eco/fault_v_h2c_top.nl.v" "$D/mapped_top_$tag.v"
echo "SYNTH_DONE $tag"; sha256sum "$D/mapped_top_$tag.v"
