#!/bin/bash
# G6 (E31): unbounded PDR proof attempt of the reduced cert-unit soundness harness (+ negative controls, non-vacuity)
cd "$(dirname "$0")"
for j in "$@"; do
  s=$(date +%s); timeout ${CAP:-1500} sby -f $j.sby > sby_$j.log 2>&1
  echo "$j exit=$? secs=$(( $(date +%s) - s )) $(grep -aE 'DONE' sby_$j.log | tail -1)"
done
