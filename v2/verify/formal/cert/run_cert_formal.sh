#!/bin/bash
# G6 (E31): reduced soundness proof of fv2_cert_unit (pair, class) + negative controls and the non-vacuity job (must FAIL)
cd "$(dirname "$0")"
for j in cert_s0 cert_s1 mut_nonstrict mut_norelease vacuity_s0; do
  s=$(date +%s); timeout 3000 sby -f $j.sby > sby_$j.log 2>&1
  echo "$j exit=$? secs=$(( $(date +%s) - s )) $(grep -aE 'DONE' sby_$j.log | tail -1)"
done
