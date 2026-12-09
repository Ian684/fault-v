#!/usr/bin/env bash
I=$HOME/fv2_asic/ppa/h2/p860x590k5
grep -aE "ECO_|Error|ERROR|Number of violations|Start .*iteration|Completing" $I/eco/r${R:-1}.log 2>/dev/null | tail -8
docker stats --no-stream --format '{{.Name}} cpu={{.CPUPerc}} mem={{.MemUsage}}' | grep fv2
