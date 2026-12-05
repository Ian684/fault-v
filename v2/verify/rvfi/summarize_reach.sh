#!/bin/bash
# Summarizes reach_K.log: the engine must return FAIL (= instruction K reachable) and the frame where it happened.
cd ~/fv2_tools/riscv-formal/cores/fv2/reach
for k in $(seq 0 20); do
  echo "reach_$k $(grep -aoE 'asserted in frame [0-9]+|engine_0 \(abc bmc3\) returned [A-Z]+' reach_$k.log | tr '\n' ' ')"
done
grep -aE 'ERROR' reach_0.log | head -3
