#!/bin/bash
# build.sh <folder with files.f> <out folder> [program ...]     the chip once, then halts, directed and serve
set -eu
R=$1 O=$2 H=$(cd "$(dirname "$0")" && pwd); shift 2
rm -rf "$O"; mkdir -p "$O"; cp "$R"/* "$O"/; cp "$H"/*.sv "$H"/*.h "$H"/*.cpp "$O"/; cd "$O"
verilator --cc --build -j "${JOBS:-8}" -O3 --x-assign fast -Wno-fatal -Wno-lint +define+FV_JTAG --top-module dbg_top --Mdir obj -CFLAGS "-O2 -march=native" $(cat files.f) dbg_top.sv > build.log 2>&1 || { grep -hE "%Error|error:" build.log | head -20; exit 1; }
I=$(verilator --getenv VERILATOR_ROOT)/include
for p in "${@:-halts directed serve}"; do for q in $p; do
    g++ -std=gnu++17 -O2 -march=native -Iobj -I"$I" -I"$I/vltstd" $q.cpp obj/Vdbg_top__ALL.a obj/libverilated.a -pthread -o $q 2> $q.log || { grep -E "error|undefined" $q.log | head; exit 1; } &
done; done; wait
for p in "${@:-halts directed serve}"; do for q in $p; do [ -x $q ] || exit 1; done; done
