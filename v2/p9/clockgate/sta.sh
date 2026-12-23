#!/bin/bash
# sta.sh <repo v2> <work> [<name> <window> <saif.gz>]
set -eu; V2=$1 W=$2; cd "$W"; cp "$V2/asic/h2c/synth/constraints.sdc" "$V2/p9/clockgate/sta.tcl" .; cp ~/fv2_asic/macros/sky130_sram_2kbyte_1rw1r_32x512_8_TT_1p8V_25C.lib sram.lib
run() { docker run --rm --user $(id -u):$(id -g) --memory=6000m -v "$W:/w" -w /w "$@" sha256:62371fe7 sta -exit -no_splash sta.tcl; }
if [ $# -gt 2 ]; then cp "$5" $3.$4.saif.gz; run -e NET=$3.sta.v -e TAG=$3 -e SAIF=$3.$4.saif.gz > $3.$4.power 2>&1; grep -E "^(Total|Sequential|Combinational|Clock|Macro|SRAMS|ICG)|nnotated" $3.$4.power; exit; fi
for n in ref cg0 cg4 cg8 cg16; do run -e NET=$n.v -e TAG=$n > $n.sta 2>&1 & done; wait
for n in ref cg0 cg4 cg8 cg16; do echo "== $n"; cat $n.sta | head -40; wc -l $n.drv; done
