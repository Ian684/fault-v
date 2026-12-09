#!/usr/bin/env bash
# Violation count after each DRT iteration (with log timestamps when present), for the given implementations.
R=${FV2_ASIC_ROOT:-$HOME/fv2_asic}/ppa/h2
for i in "$@"; do
  echo "== $i"; d=$R/$i/runs/h2_route/06-openroad-detailedrouting
  grep -hE "Number of violations|Start .* optimization iteration|repair_antennas|Inserted|antenna violations" $d/*.log | grep -vE "^\s*$" | tail -40 | tr '\n' ' ' | sed 's/\[INFO DRT-0195\] Start/\n Start/g'; echo
  stat -c '%y %n' $d/*.log | cut -c1-19,36-
done
