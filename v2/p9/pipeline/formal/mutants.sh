#!/bin/bash
# mutants.sh <repo v2> <work> [report]    six broken copies of the core; the named check of riscv-formal must fail on each. One JSON line per copy.
{
here=$(cd "$(dirname "$0")" && pwd)
one() { run "$1/run.sh" "$2" "$3/$4" "$5" 1 1200 "$7" "$6" >> "$3/$4.log" 2>&1
    # ABC finds the counterexample; sby then says ERROR because it has no SMT solver here to replay it, so the answer of ABC counts
    r=$(grep -aoE "returned [A-Z]+" "$3/$4/cores/pipeline/checks/$6.sby.log" | tail -1); ok=false; [ "$r" = "returned FAIL" ] && ok=true
    echo "{\"copy\": \"$4\", \"check\": \"$6\", \"abc\": \"${r#returned }\", \"pass\": $ok}"; }
[ "${3:-}" = report ] && run() { :; } || run() { bash "$@"; }      # report: read the logs of an earlier run
mkdir -p "$2"
one "$here" "$1" "$2" old_x_value insn reg_ch0 'assign rs1 = x1 ? x_result : m1 ? m_data : rf_rs1; ;; assign rs1 = m1 ? m_data : rf_rs1;' &
one "$here" "$1" "$2" wrong_product insn insn_mul_ch0 '(x_a + x_b) ^ 32'"'"'h5876063e ;; (x_a + x_b) ^ 32'"'"'h5876063f' &
one "$here" "$1" "$2" x0_forwarded insn insn_add_ch0 'x.rd_write && x.rd!=0 ;; x.rd_write' &
one "$here" "$1" "$2" branch_not_corrected csr pc_fwd_ch0 'taken!=x_followed ;; taken && !x_followed' &
one "$here" "$1" "$2" branch_not_corrected_pc pc pc_fwd_ch0 'taken!=x_followed ;; taken && !x_followed' &
one "$here" "$1" "$2" wrong_target_in_d pc pc_fwd_ch0 "{{19{ir[31]}},ir[31],ir[7],ir[30:25],ir[11:8],1'b0}) ;; {{19{ir[31]}},ir[31],1'b1,ir[30:25],ir[11:8],1'b0})" &
wait; exit; }
