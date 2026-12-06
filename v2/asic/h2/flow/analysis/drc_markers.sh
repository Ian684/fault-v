#!/bin/bash
# Usage (WSL): bash drc_markers.sh <impl> <iter>
img='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
R=$HOME/fv2_asic; impl=$1; it=$2; A=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/analysis
docker run --rm --memory=6000m --user "$(id -u):$(id -g)" -v "$R:/work" -v "$A:/a" \
  -e ODB=/work/ppa/h2/$impl/runs/h2_route/06-openroad-detailedrouting/drt_iter$it.odb -e OUT=/a/markers_${impl}_it$it.tsv \
  "$img" openroad -exit -no_init /a/drc_markers.tcl 2>&1 | grep -vE '^OpenROAD|^Features|^This program|^License|^\[INFO ODB' | tail -40
