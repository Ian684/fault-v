#!/bin/bash
# G5: Lemma W proof for fv2_ring_chk (W=6, W=8; exhaustive combinational check) + negative controls (must FAIL).
cd "$(dirname "$0")"
for j in ring_chk_w6 ring_chk_w8 mut_nowrap mut_unsigned; do
  s=$(date +%s); timeout 3000 sby -f $j.sby > sby_$j.log 2>&1
  echo "$j exit=$? secs=$(( $(date +%s) - s )) $(grep -aE 'DONE' sby_$j.log | tail -1)"
done
