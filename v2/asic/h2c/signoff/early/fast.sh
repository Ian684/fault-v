#!/bin/bash
# fast.sh <flow run, e.g. r70>: TT / RC max timing of runs/h2c_<run>/edit.odb into runs/h2c_<run>/sta
set -eu
export FV2_PPA=h2c FV2_TOP=fault_v_h2c_top
E=$(cd "$(dirname "$0")" && pwd); R=$HOME/fv2_asic; I=ppa/h2c/h2c_c4j/runs/h2c_$1; cd "$R"
P=$(ls -d pdk/ciel/sky130/versions/*/sky130A | head -1); mkdir -p "$I/sta"
python3 "$E/../../../h2/signoff/gen_signoff_sdc.py" "$I/edit.nl.v" "$I/sta/sdc" > "$I/sta/sdc.log" 2>&1
docker run --rm --network none --pull never --name "fv2h2c-fast-$1" --memory=8g --cpus=4 --user "$(id -u):$(id -g)" -v "$R:/work" -v "$E:/e:ro" -w /work \
  -e ODB="$I/edit.odb" -e OUT="$I/sta" -e SDC="$I/sta/sdc/constraints_reviewed.sdc" -e RULES="$P/libs.tech/openlane/rules.openrcx.sky130A.max.calibre" \
  -e TLEF="$P/libs.ref/sky130_fd_sc_hd/techlef/sky130_fd_sc_hd__max.tlef" -e SPEF="$I/sta/max.spef" \
  -e LIB="$P/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib" -e SRAM=macros/sky130_sram_2kbyte_1rw1r_32x512_8_TT_1p8V_25C.lib \
  ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302 openroad -exit -no_splash /e/fast.tcl > "$I/sta/fast.log" 2>&1 || tail -n 3 "$I/sta/fast.log"
grep ^FAST "$I/sta/fast.log"
