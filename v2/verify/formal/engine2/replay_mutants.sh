#!/bin/bash
# G5: replay engine2 formal mutant counterexamples; prints the failing assertion line
cd "$(dirname "$0")/.."
for j in engine2/mut_noring engine2/mut_errissue; do echo "replay $j: $(bash ./replay.sh $j)"; done
