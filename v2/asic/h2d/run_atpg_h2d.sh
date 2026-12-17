#!/usr/bin/env bash
# PRESILICON P4: Fault cut + ATPG (stuck-at, pseudo-random TVs + fault simulation) on the H2 s1 netlist (full-scan view).
# Note: Fault 0.9.4 crashes (SIGILL, no message) with -m 0 (or -v without -r); use min_cov > 0.
# Usage (WSL): bash run_atpg_h2d.sh <tv_count> <ceiling> <min_cov> [timeout_s]  -> ~/fv2_asic/ppa/h2d/atpg_<tv>_<ceil>/
set -euo pipefail
tv=$1; ceil=$2; cov=$3; to=${4:-14400}; R=$HOME/fv2_asic; H=$(cd "$(dirname "$0")" && pwd)
O=$R/ppa/h2d/atpg_${tv}_${ceil}; mkdir -p "$O"; cp "$H/sky130_fd_sc_hd.fault.yml" "$O/"

cp "$R/design_h2/runs/s1/06-yosys-synthesis/fault_v_asic_top.nl.v" "$O/s1.v"
# Cell models for iverilog: functional sky130 models (+ UDP primitives).
{ echo '`define FUNCTIONAL'; G=/mnt/e/Codex/Fault_V2_Diamond/gls_inputs_so2; (cd $G && sha256sum -c --ignore-missing SHA256SUMS >&2); cat $G/primitives.v $G/sky130_fd_sc_hd.v; } > "$O/cells.v"
cp "$R/macros/blackbox.v" "$O/sram_bb.v"
F=/nix/store/sp4074ri881phy0psd2pcf1dq1zqby56-fault/bin/fault
docker run --rm --network none --user "$(id -u):$(id -g)" --memory=14000m --cpus=6 -v "$O:/j" -w /j fv2-fault:cf5509f sh -c "
 date +%s > t0; $F cut --sclConfig sky130_fd_sc_hd.fault.yml --blackbox sky130_sram_2kbyte_1rw1r_32x512_8 --blackboxModel sram_bb.v --clock clk --reset reset_n --activeLow -o cut.v s1.v > cut.log 2>&1; echo cut_rc=\$? >> cut.log; date +%s > t1;
 timeout $to $F atpg --cellModel cells.v --clock clk --reset reset_n --activeLow -v $tv -r $tv -m $cov --ceiling $ceil --output-covered covered.yml -o tv.json cut.v > atpg.log 2>&1; echo atpg_rc=\$? >> atpg.log; date +%s > t2" || true
tail -3 "$O/cut.log"; tail -8 "$O/atpg.log"; ls -la "$O"
