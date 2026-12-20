#!/bin/bash
# h2c_c4j ECO round 2 (2026-12-20). Round 1 (diode-only antenna repair, margin 0) took DRT from 77,794 to 259 by
# iter 39, then held at 259 for iters 39-41 (249 at 42; 215 Shorts + 34 Metal Spacing, 132 nets). Owner: do not wait out
# a plateau. Stop round 1, freeze the newest complete snapshot (the newest file may be partial), clear the nets named in
# that iteration's DRC report and re-route them (bounded native DRT, no further antenna repair: the diodes are already
# in the snapshot). The k5r r2 pattern.
set -e
export FV2_PPA=h2c FV2_TOP=fault_v_h2c_top
H=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/eco; I=$HOME/fv2_asic/ppa/h2c/h2c_c4j
R=$I/runs/h2_eco_r1/01-openroad-detailedrouting
docker stop -t 5 fv2h2-eco-r1 2>/dev/null || true
sleep 5; [ -e $I/eco/r1.exit ] || echo "stopped by hand at a plateau (259 at iters 39-41, 249 at 42)" > $I/eco/r1.exit
src=$(ls -t $R/drt_iter*.odb | sed -n 2p); n=$(basename $src .odb); n=${n#drt_iter}
in=inputs/eco_r1_drt_iter${n}_frozen.odb
cp -n $src $I/$in; cmp $src $I/$in; sha256sum $src $I/$in
rpt=$R/$FV2_TOP.drc-$n.rpt
echo "snapshot iter $n, violations $(grep -c 'violation type' $rpt)"
grep -oE 'net:[^ ]+' $rpt | sed 's/^net://' | sort -u > $I/eco/clear_r2.txt
echo "nets $(wc -l < $I/eco/clear_r2.txt)"
FV2_MEM=${1:-7000m} bash $H/run_eco_h2.sh h2c_c4j 2 $in eco/clear_r2.txt 64 0
