#!/bin/bash
# k5 round 2: resume after the 2026-12-08 ~23:47 CST host reboot killed round 1 (DRT iter 23 in progress, 1,483
# violations) and the k5 LibreLane route (pass 2, 2,226). Starts from round 1's last snapshot, same settings.
set -e
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
E=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/eco; I=$HOME/fv2_asic/ppa/$PPA/p860x590k5
src=${1:-23}
[ -e $I/eco/r1.exit ] || echo "killed by host reboot (no exit code); last DRT count 1483 at iter 23" > $I/eco/r1.exit
[ -e $I/logs/route.exit ] || echo "killed by host reboot; pass-2 DRT 2226" > $I/KILLED_BY_REBOOT.txt
cp -n $I/runs/h2_eco_r1/01-openroad-detailedrouting/drt_iter$src.odb $I/inputs/eco_r1_drt_iter${src}_frozen.odb
sha256sum $I/inputs/eco_r1_drt_iter${src}_frozen.odb
FV2_MEM=9000m bash $E/run_eco_h2.sh p860x590k5 2 inputs/eco_r1_drt_iter${src}_frozen.odb eco/clear_none.txt 64 0
