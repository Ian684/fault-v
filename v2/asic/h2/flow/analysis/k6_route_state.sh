#!/usr/bin/env bash
I=$HOME/fv2_asic/ppa/h2/p860x590k6
ls $I/runs/h2_route 2>/dev/null; ls -la --time-style=+%m-%d_%H:%M $I/logs/route.log
grep -aE "Number of violations|GRT-0012|antenna|overflow|Running|\] Step|Starting" $I/logs/route.log | tail -8
d=$(ls -td $I/runs/h2_route/*/ 2>/dev/null | head -1); echo "$d"; ls $d | grep -E "drt_iter|odb" | tail -3
