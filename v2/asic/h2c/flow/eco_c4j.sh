#!/bin/bash
# eco_c4j.sh <new run> <base run> <ops.json>. Local timing repair (eco_c4j.py), import, DRC and antenna check.
set -eu
cd ~/fv2_asic/ppa/h2c/h2c_c4j
E=$(cd "$(dirname "$0")" && pwd)
img=$(sed -n "s/^img='\(.*\)'/\1/p" "$E/../../h2/flow/eco/run_place_eco.sh")
L=$(find -L ~/fv2_asic/pdk -name sky130_fd_sc_hd.lef | head -1)
out=runs/h2c_$1; base=runs/h2c_$2
mkdir "$out"; cp "$3" "$out/ops.json"; cp "$base/edit.def" "$base/after" "$out/"
mkdir -p tmp; g++ -O2 -shared -fPIC -o tmp/eco_path.so "$E/eco_path.cpp"
python3 "$E/eco_c4j.py" "$out" "$L" "$PWD/tmp/eco_path.so" > "eco/$1.eco" 2>&1 || { tail -n 5 "eco/$1.eco"; exit 1; }
tail -n 1 "eco/$1.eco" | cut -c1-1500
rm "$out/edit.def" "$out/after"
docker run --pull=never --rm --name "fv2h2c-eco-$1" --memory=11g --cpus=8 --user "$(id -u):$(id -g)" -v "$PWD:/i" -v "$E:/e:ro" -w /i \
  -e EDIT_DIR="$out" -e BASE_ODB="$base/edit.odb" "$img" openroad -exit -no_init /e/eco_import.tcl > "eco/$1.import" 2>&1 || { tail -n 4 "eco/$1.import"; exit 1; }
grep -E "^ROUTED|^ANT|Found" "eco/$1.import"
python3 "$E/compare_c4j.py" "$base/check.drc" "$out/check.drc" > "$out/drc_diff.txt" || true
head -n 3 "$out/drc_diff.txt"
