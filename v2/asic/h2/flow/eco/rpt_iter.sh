#!/bin/bash
# Usage (WSL): bash rpt_iter.sh <impl> <iter>  - bins one per-iteration DRT report of the main route
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
f=$(ls $HOME/fv2_asic/ppa/$PPA/$1/runs/h2_route/*-openroad-detailedrouting/drt-run-0/$TOP.drc-$2.rpt)
python3 "$(dirname "$0")/drc_bins.py" "$f"
