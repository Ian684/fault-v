#!/usr/bin/env bash
# P4 on H2C. Usage (WSL): bash run_scan_h2c.sh <chains> [synth_tag=h2c_s3] -> ~/fv2_asic/ppa/h2c_dft/scan_<chains>/
set -euo pipefail
ch=$1; tag=${2:-h2c_s3}; R=$HOME/fv2_asic; H=$(cd "$(dirname "$0")" && pwd)
O=$R/ppa/h2c_dft/scan_$ch; mkdir -p "$O"
P=$(cd "$R" && ls -d pdk/ciel/sky130/versions/*/sky130A)
docker run --rm --network none --user "$(id -u):$(id -g)" --memory=${FV2_MEM:-6000m} --cpus=4 -v "$R:/work" -v "$H:/d:ro" -w /work/ppa/h2c_dft/scan_$ch \
  -e D_LIB=/work/$P/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib \
  -e D_SRAM_LIB=/work/macros/sky130_sram_2kbyte_1rw1r_32x512_8_TT_1p8V_25C.lib \
  -e D_TLEF=/work/$P/libs.ref/sky130_fd_sc_hd/techlef/sky130_fd_sc_hd__nom.tlef \
  -e D_LEF=/work/$P/libs.ref/sky130_fd_sc_hd/lef/sky130_fd_sc_hd.lef \
  -e D_SRAM_LEF=/work/macros/sky130_sram_2kbyte_1rw1r_32x512_8.lef \
  -e D_NET=/work/design_h2c/runs/$tag/06-yosys-synthesis/fault_v_h2c_top.nl.v -e D_OUT=/work/ppa/h2c_dft/scan_$ch -e D_CHAINS=$ch \
  ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302 \
  openroad -exit -no_splash /d/scan_h2c.tcl > "$O/scan.log" 2>&1 || { tail -20 "$O/scan.log"; exit 1; }
grep -c "DFT-0005" "$O/scan.log" || true; grep -A12 "Report DFT Plan" "$O/scan.log" | head -14; grep -E "^(H2C_SCAN_DONE|\[ERROR)" "$O/scan.log"; sha256sum "$O/h2c_scan.nl.v"
