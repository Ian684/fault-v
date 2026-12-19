#!/bin/bash
# h2c_c4j ECO round 1 (2026-12-20). The route (GRT jumper-only antenna repair, DRT antenna repair off) ended at DRT
# iter 60 with 8 violations (7 met1/met2 Shorts + 1 met1 spacing, all in 1064..1094 x 2327..2360 um, 11 nets) and
# 1,843 antenna nets; stream-out then stopped at the KLayout render ("multiple top cells"), after the GDS was written.
# This round freezes the DRT output, clears only the 11 marker nets and runs the native diode-only antenna repair
# (margin 0) with a 64-iteration bounded DRT: the k5r r5 + ant pattern in one round. No plateau watcher.
set -e
export FV2_PPA=h2c FV2_TOP=fault_v_h2c_top
H=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/eco; I=$HOME/fv2_asic/ppa/h2c/h2c_c4j
D=$I/runs/h2_route/06-openroad-detailedrouting
in=inputs/h2c_c4j_drt60_frozen.odb
mkdir -p $I/eco
cp -n $D/$FV2_TOP.odb $I/$in; cmp $D/$FV2_TOP.odb $I/$in; sha256sum $D/$FV2_TOP.odb $I/$in
grep -oE 'net:[^ ]+' $D/$FV2_TOP.drc | sed 's/^net://' | sort -u > $I/eco/clear_r1.txt
echo "violations $(grep -c 'violation type' $D/$FV2_TOP.drc), nets $(wc -l < $I/eco/clear_r1.txt)"
ECO_ANT_MODE=diode_only ECO_ANT_MARGIN=0 FV2_MEM=${1:-7000m} bash $H/run_eco_h2.sh h2c_c4j 1 $in eco/clear_r1.txt 64 1
