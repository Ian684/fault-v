#!/bin/bash
# Replay the abc bmc3 counterexamples of the negative-control mutants with yosys sim; prints the failing assertion.
cd "$(dirname "$0")"
for j in mut_f6_stale_done mut_f7_err_issues mut_f8_abort_issues; do echo "replay $j: $(bash ./replay.sh $j)"; done
