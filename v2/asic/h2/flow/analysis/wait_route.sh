#!/bin/bash
# Blocks until a route stage ends (logs/route.exit) for any listed impl, or its DRT count drops to <= $1. Polls every 5 min.
# Usage (WSL): bash wait_route.sh <threshold> <impl> [impl...]
th=$1; shift
while true; do
  for i in "$@"; do
    d=$HOME/fv2_asic/ppa/h2/$i
    [ -f $d/logs/route.exit ] && { echo "$i route.exit=$(cat $d/logs/route.exit)"; exit 0; }
    v=$(grep -a 'Number of violations' $d/logs/route.log | tail -1 | grep -oE '[0-9]+' | tail -1)
    [ -n "$v" ] && [ "$v" -le "$th" ] && { echo "$i drt=$v"; exit 0; }
  done
  sleep 300
done
