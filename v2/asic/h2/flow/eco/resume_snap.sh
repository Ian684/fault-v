#!/bin/bash
# Resume an interrupted detailed route (host sleep/reboot killed it) as a bounded ECO round from its second-newest
# per-iteration snapshot (the newest may be partial). No nets cleared, no antenna repair.
# Usage (WSL): bash resume_snap.sh <impl> <run tag holding the snapshots> <new round> [mem]
set -e
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
E=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/eco; I=$HOME/fv2_asic/ppa/$PPA/$1
src=$(ls -t $I/runs/$2/*-openroad-detailedrouting/drt_iter*.odb | sed -n 2p)
in=inputs/${2}_$(basename ${src%.odb})_frozen.odb
mkdir -p $I/eco $I/inputs; : > $I/eco/clear_none.txt
echo "$2 interrupted by host sleep/reboot; resumed from $(basename $src) as round $3 at $(date -u +%FT%TZ)" >> $I/eco/INTERRUPTED.txt
cp -n $src $I/$in; sha256sum $I/$in
FV2_MEM=${4:-6500m} bash $E/run_eco_h2.sh $1 $3 $in eco/clear_none.txt 64 0
