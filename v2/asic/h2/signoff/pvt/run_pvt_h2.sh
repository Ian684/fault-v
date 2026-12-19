#!/usr/bin/env bash
# Usage (WSL): bash run_pvt_h2.sh <impl> <tag> [period_ns]  -> <impl>/signoff/<tag>/pvt/pvt[_<period>].log
set -euo pipefail
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
impl=$1; tag=$2; period=${3:-}; R=${FV2_ASIC_ROOT:-$HOME/fv2_asic}; H=$(cd "$(dirname "$0")" && pwd)
S=$R/ppa/$PPA/$impl/signoff/$tag; WD=/work/ppa/$PPA/$impl/signoff/$tag
odb=$(cd "$S" && ls runs/$tag/*-openroad-fillinsertion/$TOP.odb); rcx=$(cd "$S" && ls -d runs/$tag/*-openroad-rcx)
L=$(cd "$R" && ls -d pdk/ciel/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd/lib)
mkdir -p "$S/pvt"; log=$S/pvt/pvt${period:+_$period}.log
docker run --rm --name "fv2h2-pvt-$tag" --user "$(id -u):$(id -g)" --memory=8000m --cpus=4 -v "$R:/work" -v "$H:/pv:ro" -w "$WD/pvt" \
  -e PV_ODB="$WD/$odb" -e PV_SDC="$WD/sdc/constraints_reviewed.sdc" -e PV_SRAM=/work/macros/sky130_sram_2kbyte_1rw1r_32x512_8_TT_1p8V_25C.lib \
  -e PV_LIB_tt="/work/$L/sky130_fd_sc_hd__tt_025C_1v80.lib" -e PV_LIB_ss="/work/$L/sky130_fd_sc_hd__ss_100C_1v60.lib" \
  -e PV_LIB_ff="/work/$L/sky130_fd_sc_hd__ff_n40C_1v95.lib" ${period:+-e PV_PERIOD=$period} \
  -e PV_SPEF_nom="$WD/$rcx/nom/$TOP.nom.spef" -e PV_SPEF_min="$WD/$rcx/min/$TOP.min.spef" \
  -e PV_SPEF_max="$WD/$rcx/max/$TOP.max.spef" \
  ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302 \
  openroad -exit -no_splash /pv/pvt_sta_h2.tcl > "$log" 2>&1 || { tail -5 "$log"; exit 1; }
grep -E '^PV' "$log"
