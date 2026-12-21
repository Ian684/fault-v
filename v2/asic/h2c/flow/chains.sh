#!/bin/bash
set -eu
cd ~/fv2_asic/ppa/h2c/h2c_c4j
E=$(cd "$(dirname "$0")" && pwd)
img=$(sed -n "s/^img='\(.*\)'/\1/p" "$E/../../h2/flow/eco/run_place_eco.sh")
out=runs/h2c_$1
base=runs/h2c_$2
test -s "$out/names"
test ! -e "$out/edit.odb"
docker run --pull=never --rm --name fv2h2c-"$1" --memory=18g --cpus=8 --user "$(id -u):$(id -g)" -v "$PWD:/i" -v "$E:/e:ro" -w /i -e EDIT_DIR="$out" -e BASE_ODB="$base/${3:-edit}.odb" "$img" openroad -exit -no_init /e/chain_import.tcl >"eco/$1.import" 2>&1
python3 "$E/compare_c4j.py" "$base/check.drc" "$out/check.drc"
sha256sum "$out/edit.odb" "$out/check.drc"
date -u
