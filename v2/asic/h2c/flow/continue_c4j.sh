#!/bin/bash
set -eu
cd ~/fv2_asic/ppa/h2c/h2c_c4j
E=$(cd "$(dirname "$0")" && pwd)
img=$(sed -n "s/^img='\(.*\)'/\1/p" "$E/../../h2/flow/eco/run_place_eco.sh")
out=runs/h2c_$1
base=runs/h2c_$2
mkdir "$out"
test ! -e "$out/edit.odb"
docker run --pull=never --rm --name fv2h2c-"$1" --memory=18g --cpus=8 --user "$(id -u):$(id -g)" -v "$PWD:/i" -v "$E:/e:ro" -w /i -e CAP="${3:-4}" -e EDIT_DIR="$out" -e BASE_ODB="$base/edit.odb" "$img" openroad -exit -no_init /e/continue_c4j.tcl >"eco/$1.log" 2>&1
