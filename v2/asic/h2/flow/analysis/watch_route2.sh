#!/bin/bash
# Usage (WSL): bash watch_route2.sh <impl> - after the first DRT reaches 0: reports antenna rounds, every 10th DRT
# iteration, counts <= 50, stage changes and errors of the route stage.
L=$HOME/fv2_asic/ppa/h2/$1/logs/route.log
tail -n +1 -F "$L" 2>/dev/null | while IFS= read -r l; do
  case "$l" in
    *"Number of violations"*) n=$((n+1)); v=$(echo "$l" | grep -oE '[0-9]+' | tail -1)
       [ "$started" = 1 ] && { k=$((k+1)); if [ $((k % 10)) -eq 0 ] || [ "$v" -le 50 ]; then echo "drt#$k: $v"; fi; } ;;
    *"Running antenna repair iteration"*) started=1; k=0; echo "$l" | tr -s ' ' ;;
    *"antenna violations"*) [ "$started" = 1 ] && echo "$l" | tr -s ' ' ;;
    *"Classic - Stage"*) s=$(echo "$l" | grep -oE 'Stage [0-9]+ - [^━]*' | head -1); [ "$s" != "$last" ] && { last=$s; [ "$started" = 1 ] && echo "$s"; } ;;
    *ERROR*|*Traceback*) echo "$l" ;;
  esac
done
