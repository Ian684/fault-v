#!/bin/bash
# Usage (WSL): bash run_place_eco.sh <impl> <in odb rel> <out odb rel> <nets out rel> X0 Y0 X1 Y1 PAD DISP_X DISP_Y ["bx0 by0 bx1 by1"]
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
img='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
I=/work/ppa/$PPA/$1; E=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/eco
R=$HOME/fv2_asic
if [[ $PPA != h2 ]]; then
    E=$(cd "$(dirname "$0")" && pwd)
    R=${FV2_ASIC_ROOT:-$R}
fi
cd "$R/ppa/$PPA/$1" && mkdir -p eco
docker run --rm --name fv2h2-place-eco --memory=10000m --cpus=8 --user "$(id -u):$(id -g)" -v "$R:/work" -v "$E:/e" -w $I \
  -e ECO_ODB=$I/$2 -e OUT_ODB=$I/$3 -e OUT_NETS=$I/$4 -e X0=$5 -e Y0=$6 -e X1=$7 -e Y1=$8 -e PAD=$9 -e DISP_X=${10} -e DISP_Y=${11} -e BLK="${12:-}" \
  "$img" openroad -exit -no_init /e/place_eco.tcl > "eco/$(basename "$3" .odb).log" 2>&1
echo "exit=$?"; grep -aE 'PLACE_ECO|CENSUS|ERROR|Error|DPL-|GRT-0[0-9]+.*overflow' "eco/$(basename "$3" .odb).log" | tail -15
