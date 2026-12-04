#!/bin/bash
# runs P=1 and P=4 engine2 BMC in parallel inside one container
cd "$(dirname "$0")"
bash ./run_e2.sh e2_bmc_p1 > result_p1.txt 2>&1 &
bash ./run_e2.sh e2_bmc_p4 > result_p4.txt 2>&1
wait
cat result_p1.txt result_p4.txt
