#!/usr/bin/env bash
# Usage (WSL): bash run_power_h2.sh <impl> <tag>  -> <impl>/signoff/<tag>/power/power.log
set -euo pipefail
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
impl=$1; tag=$2; R=${FV2_ASIC_ROOT:-$HOME/fv2_asic}; H=$(cd "$(dirname "$0")" && pwd)
S=$R/ppa/$PPA/$impl/signoff/$tag; WD=/work/ppa/$PPA/$impl/signoff/$tag
odb=$(cd "$S" && ls runs/$tag/*-openroad-fillinsertion/$TOP.odb)
rcx=$(cd "$S" && ls -d runs/$tag/*-openroad-rcx)
tt=$(cd "$R" && ls pdk/ciel/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib)
mkdir -p "$S/power"
docker run --rm --name "fv2h2-power-$tag" --user "$(id -u):$(id -g)" --memory=8000m --cpus=4 -v "$R:/work" -v "$H:/pw:ro" -w "$WD/power" \
  -e PW_ODB="$WD/$odb" -e PW_LIBS="/work/$tt /work/macros/sky130_sram_2kbyte_1rw1r_32x512_8_TT_1p8V_25C.lib" \
  -e PW_SDC="$WD/sdc/constraints_reviewed.sdc" -e PW_SPEF_nom="$WD/$rcx/nom/$TOP.nom.spef" \
  -e PW_SPEF_min="$WD/$rcx/min/$TOP.min.spef" -e PW_SPEF_max="$WD/$rcx/max/$TOP.max.spef" \
  ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302 \
  openroad -exit -no_splash /pw/power_sweep_h2.tcl > "$S/power/power.log" 2>&1
grep -E '^PW_|^Total' "$S/power/power.log"
