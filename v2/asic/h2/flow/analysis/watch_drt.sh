#!/bin/bash
# Streams late detailed-route iterations (>= $2 or <= $3 violations) and errors for one implementation.
tail -n +1 -F "$HOME/fv2_asic/ppa/h2/$1/logs/route.log" 2>/dev/null | while IFS= read -r l; do
  case "$l" in
    *"Number of violations"*) n=$((n+1)); v=$(echo "$l" | grep -oE '[0-9]+' | tail -1)
       if [ $((n-1)) -ge "$2" ] || [ "$v" -le "$3" ]; then echo "iter $((n-1)): $v"; fi ;;
    *ERROR*|*Traceback*) echo "$l" ;;
  esac
done
