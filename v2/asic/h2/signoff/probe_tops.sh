#!/bin/bash
# List the top cells of the k5j stream-out GDS files (Magic and KLayout).
S=$(cd "$(dirname "$0")" && pwd); D=/work/ppa/h2/${1:-p860x590k5j}/runs/h2_route
for g in 18-magic-streamout/fault_v_asic_top.magic.gds 18-magic-streamout/fault_v_asic_top.gds 19-klayout-streamout/fault_v_asic_top.klayout.gds; do
  echo "== $g"
  bash "$S/dock.sh" klayout -b -r /so/tops.py -rd gds=$D/$g 2>&1 | grep -v '^Error while reading' | grep -v '^$' | tail -12
done
