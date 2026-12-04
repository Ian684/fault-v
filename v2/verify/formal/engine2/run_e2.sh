#!/bin/bash
# G5: engine2 bounded formal (P=1, P=4), depth 36, SymbiYosys + ABC bmc3 (LibreLane image)
cd "$(dirname "$0")"
for j in "$@"; do
  s=$(date +%s); timeout 5400 sby -f $j.sby > sby_$j.log 2>&1
  echo "$j exit=$? secs=$(( $(date +%s) - s )) $(grep -aE 'DONE' sby_$j.log | tail -1)"
done
