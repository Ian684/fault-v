#!/usr/bin/env bash
# Post-reboot check: containers, k5 route progress, k5 ECO r1 result.
I=$HOME/fv2_asic/ppa/h2/p860x590k5; D=$I/runs/h2_route/06-openroad-detailedrouting
docker ps -a --format '{{.Names}} | {{.Status}}' | grep fv2
echo "-- k5 route"; cat $I/logs/route.exit 2>/dev/null; grep -a "Number of violations" $D/openroad-detailedrouting.log | tail -4
ls -t --time-style=+%m-%d_%H:%M -l $D/*.odb | head -3
echo "-- eco r1"; cat $I/eco/r1.exit 2>/dev/null; grep -aE "ECO_|Error|ERROR|Number of violations|Killed|signal" $I/eco/r1.log | tail -12
ls $I/runs/h2_eco_r1/*/ 2>/dev/null | head; cat $I/runs/h2_eco_r1/*/eco_result.json 2>/dev/null
