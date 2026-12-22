#!/bin/bash
# build.sh <core run> <wrapper run>. Frame, wiring plan, edits, import, DRC and antennas of user_project_wrapper. Run in WSL.
# build.sh -e <wrapper run> <base wrapper run> <ops.json>      one more round of edits on a wrapper run
# build.sh -v <wrapper run> <base wrapper run>                 last step: a via on every unused pin (pin_vias.tcl)
# build.sh -s <wrapper run> <base wrapper run>                 repair of runs before w17: the straps to the supply rings (straps.tcl)
set -eu
cd ~/fv2_asic
H=$(cd "$(dirname "$0")/.." && pwd); I=ppa/h2c/wrap
img=$(sed -n "s/^img='\(.*\)'/\1/p" "$H/../h2/flow/eco/run_place_eco.sh")
pdk=$(ls -d pdk/ciel/sky130/versions/*/sky130A | head -1); L=$PWD/$pdk/libs.ref/sky130_fd_sc_hd/lef/sky130_fd_sc_hd.lef
T=~/fv2_tools/src/caravel_user_project_chipfoundry/openlane/user_project_wrapper/fixed_dont_change/user_project_wrapper.def
or() { docker run --rm --network none --pull never --name "fv2h2c-wrap-$1" --memory=11g --cpus=8 --user "$(id -u):$(id -g)" -v "$PWD:/work" -v "$H:/h:ro" -w /work "${@:3}" \
  -e PDK="/work/$pdk" "$img" openroad -exit -no_splash -no_init "$2"; }
if [ "$1" = -v ] || [ "$1" = -s ]; then
  step=pin_vias; [ "$1" = -v ] || step=straps
  N=$I/$2; B=$I/$3; mkdir "$N"
  or "$2" /h/wrapper/$step.tcl -e BASE_ODB="$B/edit.odb" -e OUT="$N" > "$N/import.log" 2>&1 || { tail -n 4 "$N/import.log"; exit 1; }
  grep -E "^PIN_VIAS|^STRAPS|^SUPPLY|^ANT|Found" "$N/import.log"; cmp "$B/after" "$N/after"; cmp "$B/edit.nl.v" "$N/edit.nl.v"
  python3 "$H/flow/compare_c4j.py" "$B/check.drc" "$N/check.drc" | head -n 3 || true
  exit
fi
if [ "$1" = -e ]; then
  N=$I/$2; B=$I/$3; old=$B/check.drc; mkdir "$N"; cp "$4" "$N/ops.json"
else
  R=ppa/h2c/h2c_c4j/runs/h2c_$1; N=$I/$2; B=$N/frame; old=$B/check.drc; mkdir -p "$B"
  python3 "$H/wrapper/assemble.py" "$R/edit.def" "$T" "$B/in.def" "$B/names.json"
  or "$2" /h/wrapper/import.tcl -e IN="$B/in.def" -e OUT="$B" > "$B/import.log" 2>&1
  python3 "$H/wrapper/plan.py" "$B/in.def" "$B/after" "$R/edit.def" "$B/names.json" "$N/ops.json"
fi
so=$PWD/$N/eco_path.so; g++ -O2 -shared -fPIC -o "$so" "$H/flow/eco_path.cpp"
cp "$B/edit.def" "$B/after" "$N/"; N=$PWD/$N; W=$PWD
(cd ppa/h2c/h2c_c4j; python3 "$H/flow/eco_c4j.py" "$N" "$L" "$so") > "$N/eco.log" 2>&1 || { tail -n 5 "$N/eco.log"; exit 1; }
tail -n 1 "$N/eco.log" | cut -c1-1500
rm "$N/edit.def" "$N/after"
or "$(basename "$N")" /h/flow/eco_import.tcl -e EDIT_DIR="/work/${N#"$W"/}" -e BASE_ODB="$B/edit.odb" > "$N/import.log" 2>&1 || { tail -n 4 "$N/import.log"; exit 1; }
grep -E "^ROUTED|^ANT|Found" "$N/import.log"
python3 "$H/flow/compare_c4j.py" "$old" "$N/check.drc" | head -n 3 || true
