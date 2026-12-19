#!/bin/bash
# Antenna round on a 0-DRC ECO result: native diode-only repair at ratio margin 0 (default; ECO_ANT_MARGIN overrides),
# no nets cleared, then a multi-threaded bounded detailed route; drt_eco.tcl records DRC and check_antennas after.
# Replaces LibreLane's post-DRT antenna loop, which re-routed single-threaded (k5: margin 10, 12,476 diodes, DRT
# restarted at 162,044 violations).
# Usage (WSL): bash eco_ant.sh <impl> <round holding the 0-DRC eco_final.odb> <new round> [mem]
set -e
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
E=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/eco
R=$HOME/fv2_asic
if [[ $PPA != h2 ]]; then
    E=$(cd "$(dirname "$0")" && pwd)
    R=${FV2_ASIC_ROOT:-$R}
fi
I=$R/ppa/$PPA/$1
src=$(ls $I/runs/h2_eco_r$2/*/eco_final.odb); in=inputs/eco_r$2_final_frozen.odb
grep -q '"native_DRC": 0' $(dirname $src)/eco_result.json || { echo "round $2 did not end at 0 DRC"; exit 1; }
cp -n $src $I/$in; sha256sum $I/$in; mkdir -p $I/eco; : > $I/eco/clear_none.txt
ECO_ANT_MARGIN=${ECO_ANT_MARGIN:-0} FV2_MEM=${4:-7000m} bash "$E/run_eco_h2.sh" $1 $3 $in eco/clear_none.txt 64 1
