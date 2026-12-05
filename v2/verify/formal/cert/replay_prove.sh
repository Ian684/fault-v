#!/bin/bash
# replay the PDR counterexamples of the cert jobs with yosys sim; prints the failing assertion and a short trace
cd "$(dirname "$0")/.."
for j in "$@"; do echo "replay $j: $(bash ./replay.sh cert/$j)"; done
