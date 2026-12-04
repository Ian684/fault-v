#!/bin/bash
# M2 (DUAL=1) extended BMC at reduced depth (depth 30 exceeded 3000 s). Usage: run_formal_m2.sh <depth>
cd "$(dirname "$0")"
D=${1:-24}
yosys -q -l yosys_dual1.log -p "read_verilog -sv -formal ../../rtl/feed/fv2_dot_engine.sv fv2_dot_engine_formal.sv; chparam -set DUAL 1 fv2_dot_engine_formal; prep -top fv2_dot_engine_formal; async2sync; dffunmap; write_smt2 -wires engine_dual1.smt2"
timeout 5000 yosys-smtbmc -s z3 -t $D engine_dual1.smt2 > bmc_dual1_d$D.log 2>&1
echo "dual=1 depth=$D exit=$? $(grep -aoE 'Status: [A-Z]+|Assert failed' bmc_dual1_d$D.log | tail -1)"
