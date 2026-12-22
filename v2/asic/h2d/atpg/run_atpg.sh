#!/usr/bin/env bash
# Stuck-at test generation for the scan netlists of H2D and H2C (PRESILICON P4), WSL.
# run_atpg.sh <out dir under $FV2_ASIC_ROOT/ppa/atpg> [h2d_open h2d_x h2c_open h2c_x ...]   THREADS=<n per run>, SEED=<n>
# Builds atpg.cpp with the MiniSat of the LibreLane image, runs the self tests, then per case net.py -> atpg -> check_verilog.py (Icarus).
# Cases: <design>_open = SRAM outputs free and SRAM inputs observed, <design>_x = outputs unknown, inputs not observed. Logs: <out>/<case>.log.
set -euo pipefail
R=${FV2_ASIC_ROOT:-$HOME/fv2_asic}; H=$(cd "$(dirname "$0")" && pwd); O=$R/ppa/atpg/$1; shift; cases=${*:-h2d_open h2d_x h2c_open h2c_x}
image='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
ms=/nix/store/7ir56hbk55sx75hz3ppjcs8hgdp3s5vw-minisat-2.2.1
P=$(ls -d "$R"/pdk/ciel/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd); L=$P/lib/sky130_fd_sc_hd__tt_025C_1v80.lib
declare -A N=([h2d]=$R/ppa/h2d/scan_8/h2d_scan.nl.v [h2c]=$R/ppa/h2c_dft/scan_8/h2c_scan.nl.v)
[ ! -e "$O" ] || { echo "already exists: $O"; exit 1; }
mkdir -p "$O/src" "$O/self"; cp "$H"/{atpg.cpp,net.py,selftest.py,check_verilog.py,run_atpg.sh} "$O/src/"; cd "$O"
dock() { docker run --rm --user "$(id -u):$(id -g)" -v "$P/verilog:/v:ro" -v "$O:/o" -w /o "$image" sh -c "$1"; }
dock "mkdir minisat && cp -r --no-preserve=mode $ms/. minisat"
g++ -O2 -march=native -std=c++17 -pthread -Iminisat/include -o atpg src/atpg.cpp minisat/lib/libminisat.a -lz
python3 -B src/selftest.py ./atpg self 300 > selftest.log 2>&1 & self=$!
python3 -B src/selftest.py cells "$L" /v/sky130_fd_sc_hd.v - "${N[@]}" > self/cells_tb.v
dock 'iverilog -g2012 -DUNIT_DELAY= -o self/cells.vvp /v/primitives.v self/cells_tb.v && vvp -n self/cells.vvp > self/cells.txt'
python3 -B src/selftest.py cells "$L" - self/cells.txt "${N[@]}" | tee cells.log
one() {
    local c=$1 d=${1%_*}; mkdir -p "bench_$c"
    python3 -B src/net.py "${N[$d]}" "$L" "$c.net" "$c.json" ram="${c#*_}" > "$c.net.log"
    nice -n 5 ./atpg "$c.net" "$c" threads="${THREADS:-4}" seed="${SEED:-1}" random=256 budget=2000 sample=400 > "$c.log" 2>&1 || { echo "$c rc=$?"; return 1; }
    python3 -B src/check_verilog.py make "$c.json" "$c" "bench_$c" > "$c.verilog.log"
    dock "cd bench_$c && iverilog -g2012 -DFUNCTIONAL -DUNIT_DELAY= -o cut.vvp /v/primitives.v /v/sky130_fd_sc_hd.v cut.v tb.v 2> build.log &&
          for q in 0 1 2 3; do vvp -n cut.vvp +lo=\$((q*16)) +hi=\$((q*16+16)) > out\$q.txt & done; wait"
    python3 -B src/check_verilog.py compare "$c.json" "$c" "bench_$c"/out?.txt >> "$c.verilog.log"
}
pids=(); for c in $cases; do one "$c" & pids+=($!); done
rc=0; for p in "$self" "${pids[@]}"; do wait "$p" || rc=1; done
sha256sum "${N[@]}" "$L" ./*.net ./*.patterns ./*.faults src/* > SHA256SUMS
cat selftest.log; for c in $cases; do echo "$c $(tail -1 "$c.log")"; tail -1 "$c.verilog.log"; done
echo "ATPG_END rc=$rc"; exit $rc
