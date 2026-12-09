#!/usr/bin/env bash
# Why is DRT slow: per-iteration wall time vs violations, thread setting, CPU use, memory, swap.
L=$HOME/fv2_asic/ppa/h2/p860x590k5/eco/r1.log
echo "== threads"; grep -aE "set_thread_count|Thread|thread" $L | head -3
echo "== per iteration (k5 eco r1): iter, violations, elapsed at end"
awk '/Start .* optimization iteration/{it=$5} /Completing 100%/{getline; el=$4} /Number of violations/{print it, $NF, el}' $L | head -30
echo "== snapshot mtimes (k5 eco r1)"; ls -l --time-style=+%m-%d_%H:%M $HOME/fv2_asic/ppa/h2/p860x590k5/runs/h2_eco_r1/*/drt_iter*.odb | awk '{print $6, $7}' | sort | sed 's#.*/##;s#^#  #' | head -30
echo "== now"; nproc; free -g | head -3; swapon --show
docker stats --no-stream --format '{{.Name}} cpu={{.CPUPerc}} mem={{.MemUsage}}' | grep fv2
for c in fv2h2-eco-r1 fv2h2-eco-r4; do docker top $c -o pid,nlwp,pcpu,rss,args 2>/dev/null | grep -i openroad | cut -c1-90; done
