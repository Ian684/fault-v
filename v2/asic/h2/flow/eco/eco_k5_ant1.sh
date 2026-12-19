#!/bin/bash
# k5 round 1: continue the post-DRT antenna re-route multi-threaded, beside the k5 LibreLane run.
# Why: after 12,476 diodes the LibreLane antenna loop re-routes single-threaded (~1-3 h per DRT iteration; iter 22->23
# went 3,782 -> 3,774). The first-pass 0-DRC checkpoint (drt_iter32.odb) was overwritten by the second pass's snapshots,
# so this starts from the latest second-pass snapshot (diodes already placed), clears no nets, repairs no antennas,
# and runs a bounded native detailed route with DRT_THREADS; drt_eco.tcl then records DRC and check_antennas.
set -e
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
E=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/eco; I=$HOME/fv2_asic/ppa/$PPA/p860x590k5
D=$I/runs/h2_route/06-openroad-detailedrouting
src=${1:-drt_iter25.odb}
mkdir -p $I/eco $I/inputs; : > $I/eco/clear_none.txt
cp -n $D/$src $I/inputs/k5_pass2_${src%.odb}_frozen.odb
sha256sum $I/inputs/k5_pass2_${src%.odb}_frozen.odb
FV2_MEM=6500m bash $E/run_eco_h2.sh p860x590k5 1 inputs/k5_pass2_${src%.odb}_frozen.odb eco/clear_none.txt 64 0
