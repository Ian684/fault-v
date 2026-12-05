#!/bin/bash
# G6 (E31): BMC depth 90 on the SMALL reduced instance (W2 in [-1,1], B2 in [-2,2], U in [0,3], WL=8), 4 jobs in parallel,
# each in its own container from the pinned LibreLane image. Results -> cert_bsmall_result.txt
cd "$(dirname "$0")"
IMG=sha256:62371fe70faeb48f0d9dc142636f9e03729e85e8ad7d72b7a42b4d90a9cb3590
[ -n "$JOBS" ] || : > cert_bsmall_result.txt
for j in ${JOBS:-bsmall_s0 bsmall_s1 bsmall_mut_nonstrict bsmall_mut_norelease bsmall_vac2_s0}; do
  ( s=$(date +%s)
    docker run --rm --user "$(id -u):$(id -g)" -v /mnt/e/Codex/Fault_V2_Diamond/fault-v/v2:/v2 -w /v2/verify/formal/cert $IMG \
      timeout ${CAP:-3600} sby -f $j.sby > sby_$j.log 2>&1
    echo "$j exit=$? secs=$(( $(date +%s) - s )) $(grep -aE 'DONE' sby_$j.log | tail -1)" >> cert_bsmall_result.txt ) &
done
wait
cat cert_bsmall_result.txt
