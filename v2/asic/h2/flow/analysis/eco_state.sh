#!/usr/bin/env bash
# k5 ECO rounds: exit codes, last DRT counts, latest snapshots.
I=$HOME/fv2_asic/ppa/h2/p860x590k5; uptime
docker ps --format '{{.Names}} | {{.Status}}' | grep fv2
for r in $I/eco/r*.log; do n=$(basename $r .log); echo "== $n exit=$(cat $I/eco/$n.exit 2>/dev/null)"
  grep -a "Number of violations" $r | tail -3 | grep -oE '[0-9]+\.' | tr '\n' ' '; echo
  grep -aE "ECO_RESULT|ECO_ANT" $r | tail -2
  ls -t --time-style=+%m-%d_%H:%M -l $I/runs/h2_eco_${n}/*/drt_iter*.odb 2>/dev/null | head -2 | awk '{print $6, $5, $7}'
done
