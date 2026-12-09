#!/usr/bin/env bash
# Summarise the cells overlapping a box (um) in a given odb (path relative to ~/fv2_asic). Usage: box_odb.sh <odb> "<x0 y0 x1 y1>"
img='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
R=$HOME/fv2_asic; A=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/analysis
docker run --rm --memory=6000m --user "$(id -u):$(id -g)" -v "$R:/work" -v "$A:/a" -e ODB=/work/$1 -e BOX="$2" "$img" \
  openroad -exit -no_init /a/box_insts.tcl 2>&1 | grep -E '^IN|^count' > /tmp/boxo.txt
grep count /tmp/boxo.txt; awk '/^IN/{print $3}' /tmp/boxo.txt | sort | uniq -c | sort -rn | head -8
