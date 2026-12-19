#!/bin/bash
# Usage (WSL): bash nets_from_rpt.sh <impl> <iter> <out rel. to impl>  - nets named in a native DRT iteration report
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
cd ~/fv2_asic/ppa/$PPA/$1
f=$(ls runs/h2_route/*-openroad-detailedrouting/drt-run-0/$TOP.drc-$2.rpt)
echo "violations $(grep -c 'violation type' $f)"
grep -oE 'net:[^ ]+' $f | sed 's/^net://' | sort -u > $3
echo "nets $(wc -l < $3)"; cat $3
