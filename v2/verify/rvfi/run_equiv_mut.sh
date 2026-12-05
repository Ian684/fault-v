#!/bin/bash
# Negative control: a one-constant mutant (PC+8) must FAIL equiv_status -assert.
img='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
V2=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2
docker run --rm --memory=3000m --cpus=2 -v "$V2:/v2" "$img" yosys -l /v2/verify/rvfi/equiv_check_mut.log /v2/verify/rvfi/equiv_check_mut.ys
echo "exit=$?"
