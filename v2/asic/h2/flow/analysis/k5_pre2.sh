#!/usr/bin/env bash
I=$HOME/fv2_asic/ppa/h2/p860x590k5
find $I -name '*.odb' -newer $I/state_route.json -printf '%TY-%Tm-%Td %TH:%TM %s %p\n' 2>/dev/null | sort | tail -20
grep -n "ratio_margin\|DRT_ANTENNA" $I/runs/h2_route/06-openroad-detailedrouting/*.log $I/runs/h2_route/06-openroad-detailedrouting/config.json 2>/dev/null | head
