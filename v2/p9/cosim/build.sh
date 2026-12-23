#!/bin/bash
# build.sh <folder with files.f> <out folder> [verilator options, e.g. +define+P9_CLIC]    one simulator per folder
set -eu
R=$1 O=$2; shift 2; H=$(cd "$(dirname "$0")" && pwd)
rm -rf "$O"; mkdir -p "$O"; cp "$R"/* "$O"/; cp "$H/probe.sv" "$O"/; cp "${BENCH:-$H/cosim.cpp}" "$O"/cosim.cpp; cd "$O"
verilator --cc --exe --build -j 8 -O3 --x-assign fast -Wno-fatal -Wno-lint --top-module cosim_top -CFLAGS "-O2 -march=native ${CXXDEFS:-}" "$@" $(cat files.f) probe.sv cosim.cpp -o cosim > build.log 2>&1 || { grep -E "%Error|error:" build.log | head -20; exit 1; }
