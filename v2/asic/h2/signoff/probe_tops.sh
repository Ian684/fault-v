#!/bin/bash
# List the top cells of the k5j stream-out GDS files (Magic and KLayout).
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
S=$(cd "$(dirname "$0")" && pwd); D=/work/ppa/$PPA/${1:-p860x590k5j}/runs/h2_route
for g in 18-magic-streamout/$TOP.magic.gds 18-magic-streamout/$TOP.gds 19-klayout-streamout/$TOP.klayout.gds; do
  echo "== $g"
  bash "$S/dock.sh" klayout -b -r /so/tops.py -rd gds=$D/$g 2>&1 | grep -v '^Error while reading' | grep -v '^$' | tail -12
done
