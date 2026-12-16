#!/usr/bin/env bash
# Usage (WSL): bash run_em_h2.sh <impl> <tag>   -> <impl>/signoff/<tag>/em/{em-VPWR.rpt,em-VGND.rpt,v-*.csv,em.log}
set -euo pipefail
impl=$1; tag=$2; R=${FV2_ASIC_ROOT:-$HOME/fv2_asic}; H=$(cd "$(dirname "$0")" && pwd)
I=$R/ppa/h2/$impl; WD=/work/ppa/h2/$impl/signoff/$tag; S=$I/signoff/$tag
odb=$(cd "$S" && ls runs/$tag/*-openroad-fillinsertion/fault_v_asic_top.odb)
spef=$(cd "$S" && ls runs/$tag/*-openroad-rcx/nom/fault_v_asic_top.nom.spef)
tt=$(cd "$R" && ls pdk/ciel/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib)
sram=$(cd "$R" && ls macros/sky130_sram_2kbyte_1rw1r_32x512_8*TT*1p8V*25C*.lib 2>/dev/null || ls macros/*.lib | head -1)
mkdir -p "$S/em"
echo "odb=$odb spef=$spef tt=$tt sram=$sram" > "$S/em/inputs.txt"
docker run --rm --name "fv2h2-em-$tag" --user "$(id -u):$(id -g)" --memory=8000m --cpus=4 -v "$R:/work" -v "$H:/em:ro" -w "$WD/em" \
  -e EM_ODB="$WD/$odb" -e EM_SPEF="$WD/$spef" -e EM_LIBS="/work/$tt /work/$sram" -e EM_SDC="$WD/sdc/constraints_reviewed.sdc" -e EM_OUT="$WD/em" \
  ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302 \
  openroad -exit -no_splash /em/em_h2.tcl > "$S/em/em.log" 2>&1
tail -3 "$S/em/em.log"
# Screen: power-grid geometry from the same odb, then the conservative check against the tech LEF limits.
docker run --rm --user "$(id -u):$(id -g)" -v "$R:/work" -v "$H:/em:ro" \
  ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302 \
  openroad -exit -no_splash -python /em/pdn_geometry.py "$WD/$odb" 2>&1 | grep -E '^(MINW|VIA) ' > "$S/em/pdn_geometry.txt"
tlef=$(ls "$R"/pdk/ciel/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd/techlef/sky130_fd_sc_hd__nom.tlef)
python3 "$H/check_em_h2.py" "$tlef" "$S/em/pdn_geometry.txt" "$S/em/em_screen.json" "$S/em/em-VPWR.rpt" "$S/em/em-VGND.rpt"
