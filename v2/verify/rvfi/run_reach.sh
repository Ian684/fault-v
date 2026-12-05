#!/bin/bash
# Runs the 21 reachability checks (expected: every one FAILs = reachable). Needs run_rvfi.sh to have staged cores/fv2.
img='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
V2=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2; RF=$HOME/fv2_tools/riscv-formal; R=$RF/cores/fv2/reach
rm -rf "$R"; mkdir -p "$R"; cp "$V2/verify/rvfi/reach/reach.sv" "$V2/verify/rvfi/reach/gen_reach.py" "$R/"
docker run --rm --memory=3000m --cpus=2 --user "$(id -u):$(id -g)" -v "$RF:/rf" -w /rf/cores/fv2/reach "$img" bash -c '
python3 gen_reach.py
for k in $(seq 0 20); do timeout 1800 sby -f reach_$k.sby > reach_$k.log 2>&1; echo "reach_$k exit=$? $(grep -aoE "returned (PASS|FAIL)|DONE \(.*" reach_$k.log | tr "\n" " ")"; done'
