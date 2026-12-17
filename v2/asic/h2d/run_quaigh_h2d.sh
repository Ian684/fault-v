#!/usr/bin/env bash
# PRESILICON P4: stuck-at ATPG with Quaigh (SAT-based, full-scan assumption) on the Fault-cut H2 s1 netlist.
# Fault's own PRNG ATPG runs out of memory on this size (atpg_200_1000: rc 137 at the 14 GB limit after 108 s).
# Usage (WSL): bash run_quaigh_h2d.sh [timeout_s] -> ~/fv2_asic/ppa/h2d/quaigh/
set -euo pipefail
to=${1:-14400}; R=$HOME/fv2_asic; O=$R/ppa/h2d/quaigh; mkdir -p "$O"
L=$(cd "$R" && ls -d pdk/ciel/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd/lib)/sky130_fd_sc_hd__tt_025C_1v80.lib
cp "$R/ppa/h2d/atpg_200_1000/cut.v" "$O/cut.v"; cp "$R/$L" "$O/cells.lib"
Q=$(docker run --rm fv2-fault:cf5509f sh -c 'ls -d /nix/store/*quaigh-0.0.6-bin/bin/quaigh')
docker run --rm --network none --user "$(id -u):$(id -g)" --memory=12000m -v "$O:/j" -w /j -e HOME=/j fv2-fault:cf5509f sh -c "
 date +%s > t0; /nix/store/pf2jd7v132lcj3059b58pwiz3171553i-python3.11-nl2bench/bin/nl2bench -o cut.bench -l cells.lib cut.v > nl2bench.log 2>&1; echo nl2bench_rc=\$? >> nl2bench.log; date +%s > t1
 $Q show cut.bench > show.log 2>&1
 timeout $to $Q atpg -o patterns.txt cut.bench > atpg.log 2>&1; echo atpg_rc=\$? >> atpg.log; date +%s > t2" || true
tail -3 "$O/nl2bench.log"; cat "$O/show.log" | head -20; tail -20 "$O/atpg.log"; ls -la "$O"
