#!/usr/bin/env bash
# Print the latest DRT / antenna progress lines for the given implementations.
R=${FV2_ASIC_ROOT:-$HOME/fv2_asic}/ppa/h2
for i in "$@"; do
  echo "== $i"; ls -t $R/$i/runs/h2_route 2>/dev/null | head -3
  d=$(ls -td $R/$i/runs/h2_route/*/ 2>/dev/null | head -1); echo "dir $d"
  grep -hE "Completing|Number of violations|antenna|ANT|iter" $d/*.log 2>/dev/null | tail -6
  [ -e $R/$i/route.exit ] && echo "exit $(cat $R/$i/route.exit)"
done
