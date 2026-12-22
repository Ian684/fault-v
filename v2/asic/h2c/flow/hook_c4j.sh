#!/bin/bash
# hook_c4j.sh <new run> <base run> <run with inserted.odb and diodes.tsv | sites>. Diodes on stubs, existing wires untouched.
# "sites": the script chooses free sites itself for the violations in <base run>/antenna.rpt.
set -eu
cd ~/fv2_asic/ppa/h2c/h2c_c4j
E=$(cd "$(dirname "$0")" && pwd)
img=$(sed -n "s/^img='\(.*\)'/\1/p" "$E/../../h2/flow/eco/run_place_eco.sh")
L=$(find -L ~/fv2_asic/pdk -name sky130_fd_sc_hd.lef | head -1)
out=runs/h2c_$1; base=runs/h2c_$2; ins=runs/h2c_$3; rpt=
[ "$3" != sites ] || { ins=; rpt=$base/antenna.rpt; }
[ -e "$out" ] || { mkdir "$out"; [ -z "$ins" ] || cp "$ins/diodes.tsv" "$out/"; }
or() { docker run --pull=never --rm --name fv2h2c-hook --memory=10g --cpus=8 --user "$(id -u):$(id -g)" -v "$PWD:/i" -v "$E:/e:ro" -w /i \
  -e EDIT_DIR="$out" -e BASE_ODB="$1" -e INSERTED="${ins:+$ins/inserted.odb}" "$img" openroad -exit -no_init "/e/$2" > "eco/$3" 2>&1 || { tail -3 "eco/$3"; exit 1; }; }
[ -e "$out/patch.def" ] || { or "$base/edit.odb" hook_prep.tcl "$1.prep"; python3 "$E/hook_c4j.py" "$out" "$L" $rpt > "eco/$1.hook"; grep -E "radius|NONE" "eco/$1.hook" || true; }
or "$base/edit.odb" hook_prep.tcl "$1.prep2"; grep ADDED "eco/$1.prep2"
or "$out/base.odb" chain_import.tcl "$1.import"
python3 "$E/compare_c4j.py" "$base/check.drc" "$out/check.drc" || true
or "$out/edit.odb" ant_c4j.tcl "$1.ant"; grep -E "^ANT|Found" "eco/$1.ant"
sha256sum "$out/edit.odb" "$out/check.drc"
