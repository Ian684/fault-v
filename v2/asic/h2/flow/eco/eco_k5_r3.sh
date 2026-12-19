#!/bin/bash
# k5 round 3: round 2 plateaued (1,483 -> 1,471, 1,469, 1,469 at iters 7-9); ~1,300 of the 1,469 violations sit in
# 1645..1730 x 2280..2340 um (top-right corner of dmem banks[2]). Stop round 2, freeze its newest snapshot, clear
# the wires of the nets in that box, and re-route (bounded native DRT). Runs beside the k6 re-implementation.
set -e
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
E=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/eco; I=$HOME/fv2_asic/ppa/$PPA/p860x590k5
docker stop -t 5 fv2h2-eco-r2 2>/dev/null || true
sleep 5; [ -e $I/eco/r2.exit ] || echo "stopped by hand at a plateau (1469 at iters 8-9)" > $I/eco/r2.exit
src=$(ls -t $I/runs/h2_eco_r2/01-openroad-detailedrouting/drt_iter*.odb | sed -n 2p)   # newest may be partial
cp -n $src $I/inputs/eco_r2_$(basename ${src%.odb})_frozen.odb; in=inputs/eco_r2_$(basename ${src%.odb})_frozen.odb
sha256sum $I/$in
bash $E/make_clear_list.sh p860x590k5 $in eco/clear_r3.txt 1645 2280 1730 2340
wc -l < $I/eco/clear_r3.txt
FV2_MEM=7000m bash $E/run_eco_h2.sh p860x590k5 3 $in eco/clear_r3.txt 64 0
