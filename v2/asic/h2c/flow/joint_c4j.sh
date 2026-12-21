#!/bin/bash
set -eu
cd ~/fv2_asic/ppa/h2c/h2c_c4j
E=$(dirname "$0")
out=runs/h2c_$1
mkdir "$out"
exec >eco/$1.prep 2>&1
g++ -std=c++17 -O3 -shared -fPIC "$E/joint_search.cpp" -o "$out/joint_search.so"
python3 "$E/joint_c4j.py" "$out" runs/h2c_$2 "$3"
if test -s "$out/names"; then bash "$E/chains.sh" "$1" "$2" "$4"; fi
