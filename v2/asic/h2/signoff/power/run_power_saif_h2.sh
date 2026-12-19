#!/usr/bin/env bash
# Usage (WSL): bash run_power_saif_h2.sh <impl> <tag> <saif_run_dir>  -> <saif_run_dir>/power/<window>_<corner>.log
set -euo pipefail
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
impl=$1; tag=$2; run=$(realpath "$3"); R=${FV2_ASIC_ROOT:-$HOME/fv2_asic}; H=$(cd "$(dirname "$0")" && pwd)
S=$R/ppa/$PPA/$impl/signoff/$tag; WD=/work/ppa/$PPA/$impl/signoff/$tag
odb=$(cd "$S" && ls runs/$tag/*-openroad-fillinsertion/$TOP.odb)
rcx=$(cd "$S" && ls -d runs/$tag/*-openroad-rcx)
tt=$(cd "$R" && ls pdk/ciel/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib)
mkdir -p "$run/power"
for w in active idle; do for c in nom min max; do
  docker run --pull=never --rm --user "$(id -u):$(id -g)" --memory=8000m --cpus=4 -v "$R:/work:ro" -v "$H:/pw:ro" -v "$run:/data:ro" \
    -e PW_ODB="$WD/$odb" -e PW_LIBS="/work/$tt /work/macros/sky130_sram_2kbyte_1rw1r_32x512_8_TT_1p8V_25C.lib" \
    -e PW_SDC="$WD/sdc/constraints_reviewed.sdc" -e PW_SPEF="$WD/$rcx/$c/$TOP.$c.spef" \
    -e PW_SAIF="/data/$w.pins.saif.gz" -e PW_TAG="${w}_$c" \
    ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302 \
    openroad -exit -no_splash /pw/power_saif_h2.tcl > "$run/power/${w}_$c.log" 2>&1
  echo "${w}_$c"; grep -E '^Total|^Sequential|^Combinational|^Clock|^Macro|annotated' "$run/power/${w}_$c.log" | head -8
done; done
