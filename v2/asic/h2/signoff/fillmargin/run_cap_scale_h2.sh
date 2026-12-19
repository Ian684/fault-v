#!/usr/bin/env bash
# Usage (WSL): bash run_cap_scale_h2.sh <impl> <tag> -> <impl>/signoff/<tag>/fillmargin/{fc.log, spef/}
set -euo pipefail
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
impl=$1; tag=$2; R=${FV2_ASIC_ROOT:-$HOME/fv2_asic}; H=$(cd "$(dirname "$0")" && pwd)
S=$R/ppa/$PPA/$impl/signoff/$tag; WD=/work/ppa/$PPA/$impl/signoff/$tag
odb=$(cd "$S" && ls runs/$tag/*-openroad-fillinsertion/$TOP.odb); rcx=$(cd "$S" && ls -d runs/$tag/*-openroad-rcx)
L=$(cd "$R" && ls -d pdk/ciel/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd/lib)
mkdir -p "$S/fillmargin/spef"; log=$S/fillmargin/${FM_LOG:-fc.log}
for rc in nom max min; do cp "$S/$rcx/$rc/$TOP.$rc.spef" "$S/fillmargin/spef/${rc}_raw.spef"; for f in 1.0 1.1 1.2 1.5; do
  awk -v F=$f -f "$H/scale_spef.awk" "$S/$rcx/$rc/$TOP.$rc.spef" > "$S/fillmargin/spef/${rc}_${f}.spef"; done; done
docker run --rm --name "fv2h2-fc-$tag" --user "$(id -u):$(id -g)" --memory=8000m --cpus=4 -v "$R:/work" -v "$H:/fm:ro" -w "$WD/fillmargin" \
  -e PV_ODB="$WD/$odb" -e PV_SDC="$WD/sdc/constraints_reviewed.sdc" -e PV_SRAM=/work/macros/sky130_sram_2kbyte_1rw1r_32x512_8_TT_1p8V_25C.lib \
  -e PV_LIB_tt="/work/$L/sky130_fd_sc_hd__tt_025C_1v80.lib" -e PV_LIB_ss="/work/$L/sky130_fd_sc_hd__ss_100C_1v60.lib" \
  -e PV_LIB_ff="/work/$L/sky130_fd_sc_hd__ff_n40C_1v95.lib" -e FM_SPEF_DIR="$WD/fillmargin/spef" ${FM_POINTS:+-e FM_POINTS="$FM_POINTS"} ${FM_FACTORS:+-e FM_FACTORS="$FM_FACTORS"} \
  ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302 \
  openroad -exit -no_splash /fm/cap_scale_h2.tcl > "$log" 2>&1 || { tail -5 "$log"; exit 1; }
grep -E "^FC" "$log"; rm -rf "$S/fillmargin/spef"
