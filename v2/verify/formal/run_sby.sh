#!/bin/bash
# G2 extended-harness formal via SymbiYosys + ABC (bit-level; z3 4.8.12 ran out of memory at step 0, see G2 report).
# Runs inside the LibreLane image (yosys 0.62 + sby + yosys-abc; no yices, so PDR traces are replayed with replay.sh).
# Usage: run_sby.sh <job...>
cd "$(dirname "$0")"
for j in "$@"; do
  s=$(date +%s)
  timeout 3000 sby -f $j.sby > sby_$j.log 2>&1
  echo "$j exit=$? secs=$(( $(date +%s) - s )) $(grep -aE 'summary|DONE' sby_$j.log | tail -2 | tr '\n' ' ')"
done
