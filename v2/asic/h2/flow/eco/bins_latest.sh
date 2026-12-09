#!/bin/bash
# Usage (WSL): bash bins_latest.sh <impl> <run tag>  - bins the newest per-iteration DRT report of a run
f=$(ls -t $HOME/fv2_asic/ppa/h2/$1/runs/$2/*/drt-run-0/*.drc-*.rpt 2>/dev/null | head -1)
[ -z "$f" ] && f=$(ls -t $HOME/fv2_asic/ppa/h2/$1/runs/$2/*/*.drc* | head -1)
echo "$f"; python3 "$(dirname "$0")/drc_bins.py" "$f"
