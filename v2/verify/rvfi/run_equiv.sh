#!/bin/bash
# Runs equiv_check.ys in the pinned LibreLane image (memory-capped so it can share WSL with a G9 route).
img='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
V2=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2
docker run --rm --memory=3000m --cpus=2 -v "$V2:/v2" "$img" yosys -l /v2/verify/rvfi/equiv_check.log /v2/verify/rvfi/equiv_check.ys
echo "exit=$?"
