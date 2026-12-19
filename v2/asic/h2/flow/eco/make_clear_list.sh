#!/bin/bash
# Usage (WSL): bash make_clear_list.sh <impl> <odb relative to impl> <out relative to impl> X0 Y0 X1 Y1 [maxfo]
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
img='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
R=$HOME/fv2_asic; I=/work/ppa/$PPA/$1; E=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/eco
docker run --rm --memory=6000m --user "$(id -u):$(id -g)" -v "$R:/work" -v "$E:/e" \
  -e ODB=$I/$2 -e OUT=$I/$3 -e X0=$4 -e Y0=$5 -e X1=$6 -e Y1=$7 -e MAXFO=${8:-40} \
  "$img" openroad -exit -no_init /e/hotspot_nets.tcl 2>&1 | grep -E 'HOTSPOT|Error'
