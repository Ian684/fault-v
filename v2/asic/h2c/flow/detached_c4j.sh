#!/bin/bash
# Run from Ubuntu-D with an absolute script path. Detach Docker itself.
set -eu
cd ~/fv2_asic/ppa/h2c/h2c_c4j
E=$(cd "$(dirname "$0")" && pwd)
img=$(sed -n "s/^img='\(.*\)'/\1/p" "$E/../../h2/flow/eco/run_place_eco.sh")
[[ $1 =~ ^r[0-9]+[a-z]?$ && $2 =~ ^r[0-9]+[a-z]?$ && $3 =~ ^[a-zA-Z0-9_]+$ && $4 =~ ^[0-9]+$ ]]
if docker ps --format '{{.Names}}' | grep -q '^fv2h2c-r'; then
  echo "H2C container still running" >&2
  exit 1
fi
mode=${5:-continue}
[[ $mode == continue || $mode == diode || $mode == clear ]]
out=runs/h2c_$1
base=runs/h2c_$2/$3.odb
test -s "$base"
test ! -e "eco/$1.log"
mkdir "$out"
docker run -d --pull=never --rm --name fv2h2c-"$1" --memory=18g --cpus=8 \
  --user "$(id -u):$(id -g)" -v "$PWD:/i" -v "$E:/e:ro" -w /i \
  -e CAP="$4" -e EDIT_DIR="$out" -e BASE_ODB="$base" -e MODE="$mode" -e RUN="$1" \
  "$img" bash -c 'openroad -exit -no_init /e/${MODE}_c4j.tcl >eco/$RUN.log 2>&1
  rc=$?
  echo "$rc" >eco/$RUN.exit
  exit "$rc"'
