#!/bin/bash
# Usage (WSL): bash rpt_iter.sh <impl> <iter>  - bins one per-iteration DRT report of the main route
f=$(ls $HOME/fv2_asic/ppa/h2/$1/runs/h2_route/*-openroad-detailedrouting/drt-run-0/fault_v_asic_top.drc-$2.rpt)
python3 "$(dirname "$0")/drc_bins.py" "$f"
