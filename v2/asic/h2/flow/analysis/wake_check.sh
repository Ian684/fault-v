#!/usr/bin/env bash
uptime; date
docker ps --format '{{.Names}} | {{.Status}}' | grep fv2
I=$HOME/fv2_asic/ppa/h2
echo "-- r3"; cat $I/p860x590k5/eco/r3.exit 2>/dev/null; wc -l < $I/p860x590k5/eco/clear_r3.txt
grep -a "Number of violations" $I/p860x590k5/eco/r3.log | tail -6 | grep -oE '[0-9]+\.' | tr '\n' ' '; echo
grep -aE "ECO_" $I/p860x590k5/eco/r3.log | tail -3
echo "-- k6"; ls $I/p860x590k6/logs; for f in $I/p860x590k6/logs/*.exit; do echo "$f $(cat $f)"; done
tail -c 400 $I/p860x590k6/logs/place.log
