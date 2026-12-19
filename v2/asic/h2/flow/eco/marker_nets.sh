#!/bin/bash
# Usage (WSL): bash marker_nets.sh <impl> <odb rel. to impl> <iter> <out rel. to impl>
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
img='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
R=$HOME/fv2_asic; I=/work/ppa/$PPA/$1; E=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/eco
docker run --rm --memory=6000m --user "$(id -u):$(id -g)" -v "$R:/work" -v "$E:/e" -e ODB=$I/$2 -e IT=$3 -e OUT=$I/$4 \
  "$img" openroad -exit -no_init /e/marker_nets.tcl 2>&1 | grep -E 'MARKER_NETS|Error'
