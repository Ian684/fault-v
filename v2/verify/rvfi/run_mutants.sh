#!/bin/bash
# E20 negative controls: each mutant must FAIL the listed checks (bmc3 finds a counterexample).
S=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/verify/rvfi/run_rvfi.sh
RF=$HOME/fv2_tools/riscv-formal
for spec in "fv2_mut_alu:insn_add_ch0 insn_addi_ch0" "fv2_mut_pc8:insn_add_ch0 pc_fwd_ch0"; do
  core=${spec%%:*}; checks=${spec#*:}
  rm -f "$RF/cores/$core/results.txt"
  FV2_CORE=$core FV2_ELAB=/v2/verify/rvfi/mutants/elab_$core.ys FV2_RVFI_TIMEOUT=1800 bash "$S" $checks > /dev/null 2>&1
  while read -r l; do echo "$core $l"; done < "$RF/cores/$core/results.txt"
done
