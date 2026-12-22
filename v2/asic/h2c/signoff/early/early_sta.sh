#!/bin/bash
# early_sta.sh <signoff tag>: RCX x3 and TT/SS/FF x RC STA from the filled odb, before the sign-off chain gets there.
# Results are for planning repairs. The sign-off numbers come from run_signoff.sh.
set -eu
export FV2_PPA=h2c FV2_TOP=fault_v_h2c_top
E=$(cd "$(dirname "$0")" && pwd); H2=$(cd "$E/../../../h2/signoff" && pwd); R=$HOME/fv2_asic
I=ppa/h2c/h2c_c4j/signoff/$1; cd "$R/$I"; mkdir -p early; F=$(ls -d runs/$1/*-openroad-fillinsertion)
image='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
P=$(cd "$R" && ls -d pdk/ciel/sky130/versions/*/sky130A | head -1); L=/work/$P/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__
d() { docker run --rm --network none --pull never --user "$(id -u):$(id -g)" -v "$R:/work" -v "$E:/e:ro" -v "$H2/pvt:/pv:ro" -w "/work/$I/early" "$@"; }
python3 "$H2/gen_signoff_sdc.py" "$F/$FV2_TOP.nl.v" early/sdc > early/sdc.log 2>&1
for c in nom min max; do
  [ -s early/$c.spef ] || d --name fv2h2c-rcx-$c --memory=5g --cpus=2 -e ODB="/work/$I/$F/$FV2_TOP.odb" -e RULES="/work/$P/libs.tech/openlane/rules.openrcx.sky130A.$c.calibre" \
    -e TLEF="/work/$P/libs.ref/sky130_fd_sc_hd/techlef/sky130_fd_sc_hd__$c.tlef" -e SPEF=$c.spef "$image" openroad -exit -no_splash /e/rcx.tcl > early/rcx_$c.log 2>&1 &
done; wait
ls -la early/*.spef
sta() { d --name "fv2h2c-$1" --memory=8g --cpus=4 -e OUT="/work/$I/early" -e PV_ODB="/work/$I/$F/$FV2_TOP.odb" -e PV_SDC="/work/$I/early/sdc/constraints_reviewed.sdc" \
  -e PV_SRAM=/work/macros/sky130_sram_2kbyte_1rw1r_32x512_8_TT_1p8V_25C.lib -e PV_LIB_tt=${L}tt_025C_1v80.lib -e PV_LIB_ss=${L}ss_100C_1v60.lib -e PV_LIB_ff=${L}ff_n40C_1v95.lib \
  -e PV_SPEF_nom=nom.spef -e PV_SPEF_min=min.spef -e PV_SPEF_max=max.spef "$image" openroad -exit -no_splash "$2" > "early/$1.log" 2>&1 || tail -4 "early/$1.log"; }
sta viol /e/viol.tcl & sta pvt /pv/pvt_sta_h2.tcl & wait
grep '^PV' early/pvt.log
