#!/usr/bin/env bash
I=$HOME/fv2_asic/ppa/h2/p860x590k6
tail -c 500 $I/eco/r1.log; echo; grep -ac 'Number of violations' $I/eco/r1.log
ls -t $I/runs/h2_eco_r1/*/ | grep -E 'rpt$|drc' | head -3
grep -a 'Number of violations' $I/runs/h2_eco_r1/*/*.log 2>/dev/null | tail -5
