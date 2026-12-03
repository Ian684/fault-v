#!/bin/bash
# Negative control: BMC on the stale-done mutant (fix reverted) must FAIL.
cd "$(dirname "$0")"
yosys -q -p "read_verilog -sv -formal ../feed/mutants/e5_stale_done.sv fv2_dot_engine_formal.sv; chparam -set DUAL 1 fv2_dot_engine_formal; prep -top fv2_dot_engine_formal; async2sync; dffunmap; write_smt2 -wires mut_e5.smt2"
timeout 1200 yosys-smtbmc -s z3 -t 30 mut_e5.smt2 > bmc_mut_e5.log 2>&1; echo "e5 exit=$? $(grep -E 'Status' bmc_mut_e5.log | tail -1)"
