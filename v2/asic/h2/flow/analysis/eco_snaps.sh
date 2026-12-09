#!/usr/bin/env bash
I=$HOME/fv2_asic/ppa/h2/p860x590k5
docker ps -a --format '{{.Names}} | {{.Status}}'; uptime
ls -t --time-style=+%m-%d_%H:%M -l $I/runs/h2_eco_r1/*/drt_iter*.odb | head -4
ls $I/runs/h2_eco_r1/; ls $I/eco; tail -c 300 $I/eco/r1.log
grep -ac "Number of violations" $I/eco/r1.log
