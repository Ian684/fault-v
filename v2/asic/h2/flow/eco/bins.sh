#!/bin/bash
# Usage (WSL): bash bins.sh <impl> <run tag>
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
python3 "$(dirname "$0")/drc_bins.py" "$(ls $HOME/fv2_asic/ppa/$PPA/$1/runs/$2/*/$TOP.drc | head -1)"
