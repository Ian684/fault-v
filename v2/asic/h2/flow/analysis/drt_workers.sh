#!/usr/bin/env bash
L=$HOME/fv2_asic/ppa/h2/p860x590k5/eco/r1.log
grep -aiE "gcell|clip|worker|batch|ripup|offset" $L | sort | uniq -c | sort -rn | head -15
grep -aE "GCELLGRID|gcell" $HOME/fv2_asic/ppa/h2/p860x590k5/runs/h2_eco_r1/*/*.log 2>/dev/null | head -5
