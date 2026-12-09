#!/usr/bin/env bash
D=$HOME/fv2_asic/ppa/h2/p860x590k5/runs/h2_route/06-openroad-detailedrouting
ls -la --time-style=+%m-%d_%H:%M $D | grep -E 'iter(2[6-9]|3[0-9])\.odb|\.odb$' | grep -v 'iter[0-9]\.odb\|iter1[0-9]\.odb\|iter2[0-5]\.odb'
grep -c "Number of violations" $D/openroad-detailedrouting.log; grep "Number of violations" $D/openroad-detailedrouting.log | tail -3
