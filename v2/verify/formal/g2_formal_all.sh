#!/bin/bash
# G2 formal batch: negative-control mutants (must FAIL), BMC depth 40 and PDR (unbounded) for M1/M2.
cd "$(dirname "$0")"
bash ./run_sby.sh mut_f6_stale_done mut_f7_err_issues mut_f8_abort_issues ext_bmc_dual1 ext_bmc_dual0 ext_prove_dual1 ext_prove_dual0
for j in mut_f6_stale_done mut_f7_err_issues mut_f8_abort_issues; do echo "replay $j: $(bash ./replay.sh $j)"; done
