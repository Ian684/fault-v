#!/bin/bash
# Usage (WSL): bash bins.sh <impl> <run tag>
python3 "$(dirname "$0")/drc_bins.py" "$(ls $HOME/fv2_asic/ppa/h2/$1/runs/$2/*/fault_v_asic_top.drc | head -1)"
