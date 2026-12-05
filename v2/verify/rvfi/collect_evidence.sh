#!/bin/bash
# Copies riscv-formal results/logs into v2/evidence/g3/rvfi/ (WSL). Large engine work dirs are not copied.
V2=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2; RF=$HOME/fv2_tools/riscv-formal; E=$V2/evidence/g3/rvfi
mkdir -p "$E/logs" "$E/mutants" "$E/reach"
cp "$RF/cores/fv2/results.txt" "$E/results_main.txt"
cp "$RF/cores/fv2/checks/"*.log "$E/logs/" 2>/dev/null
cp "$RF/cores/fv2/checks/"*.sby "$E/logs/"
for c in fv2_mut_alu fv2_mut_pc8; do cp "$RF/cores/$c/results.txt" "$E/mutants/results_$c.txt"; for f in "$RF/cores/$c/checks/"*.log; do cp "$f" "$E/mutants/${c}_$(basename "$f")"; done; done
cp "$RF/cores/fv2/reach/"*.log "$RF/cores/fv2/reach/"*.sby "$E/reach/"
bash "$V2/verify/rvfi/summarize_reach.sh" > "$E/reach/summary.txt"
cp "$V2/verify/rvfi/build/fv2.v" "$E/fv2_cpu_tap_flat.v"
(cd "$RF" && git rev-parse HEAD) > "$E/riscv_formal_commit.txt"
echo done
