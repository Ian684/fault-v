#!/bin/bash
# Usage (WSL): bash nets_from_rpt.sh <impl> <iter> <out rel. to impl>  - nets named in a native DRT iteration report
cd ~/fv2_asic/ppa/h2/$1
f=$(ls runs/h2_route/*-openroad-detailedrouting/drt-run-0/fault_v_asic_top.drc-$2.rpt)
echo "violations $(grep -c 'violation type' $f)"
grep -oE 'net:[^ ]+' $f | sed 's/^net://' | sort -u > $3
echo "nets $(wc -l < $3)"; cat $3
