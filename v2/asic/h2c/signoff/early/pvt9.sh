#!/bin/bash
# pvt9.sh <flow run>: RC nom/min/max extraction and TT/SS/FF STA of runs/h2c_<run>/edit.odb, everything in parallel.
# RUNDIR=<dir under ~/fv2_asic> for another layout (its sta/sdc/constraints_reviewed.sdc must exist), DERATE=<percent> for OCV.
set -eu
export FV2_PPA=h2c FV2_TOP=fault_v_h2c_top
E=$(cd "$(dirname "$0")" && pwd); R=$HOME/fv2_asic; I=${RUNDIR:-ppa/h2c/h2c_c4j/runs/h2c_$1}; cd "$R"
P=$(ls -d pdk/ciel/sky130/versions/*/sky130A | head -1); mkdir -p "$I/sta"
[ -s "$I/sta/sdc/constraints_reviewed.sdc" ] || python3 "$E/../../../h2/signoff/gen_signoff_sdc.py" "$I/edit.nl.v" "$I/sta/sdc" > "$I/sta/sdc.log" 2>&1
d() { local n=$1; shift; docker run --rm --network none --pull never --name "fv2h2c-$n-$R1" --memory=6g --cpus=4 --user "$(id -u):$(id -g)" -v "$R:/work" -v "$E:/e:ro" -w /work "$@"; }
R1=$1; img=ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302
for c in nom min max; do
  [ -s "$I/sta/$c.spef" ] || d "rcx$c" -e ODB="$I/edit.odb" -e RULES="$P/libs.tech/openlane/rules.openrcx.sky130A.$c.calibre" -e TLEF="$P/libs.ref/sky130_fd_sc_hd/techlef/sky130_fd_sc_hd__$c.tlef" -e SPEF="$I/sta/$c.spef" $img openroad -exit -no_splash /e/rcx.tcl > "$I/sta/rcx_$c.log" 2>&1 &
done; wait
for v in tt_025C_1v80 ss_100C_1v60 ff_n40C_1v95; do
  d "${v%%_*}" -e ODB="$I/edit.odb" -e OUT="$I/sta" -e PVT="${v%%_*}" -e DERATE="${DERATE:-0}" -e LIB="$P/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__$v.lib" \
    -e SRAM=macros/sky130_sram_2kbyte_1rw1r_32x512_8_TT_1p8V_25C.lib -e SDC="$I/sta/sdc/constraints_reviewed.sdc" $img openroad -exit -no_splash /e/corner.tcl > "$I/sta/${v%%_*}.log" 2>&1 &
done; wait
grep -h '^PV' "$I"/sta/{tt,ss,ff}.log | tee "$I/sta/pvt9.txt"
