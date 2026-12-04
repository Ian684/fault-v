#!/bin/bash
# Extended-harness BMC for both modes. Usage: run_formal_v2.sh <depth>; logs bmc_ext_dual{0,1}_d<depth>.log
cd "$(dirname "$0")"
D=${1:-24}
ulimit -v 8000000   # 8 GB cap: a runaway solver must fail alone, not take down the WSL VM (G2 incident)
for dual in 0 1; do
  yosys -q -l yosys_ext_dual$dual.log -p "read_verilog -sv -formal ../../rtl/feed/fv2_dot_engine.sv fv2_dot_engine_formal.sv; chparam -set DUAL $dual fv2_dot_engine_formal; prep -top fv2_dot_engine_formal; async2sync; dffunmap; write_smt2 -wires ext_dual$dual.smt2" || { echo "YOSYS FAIL dual=$dual"; continue; }
  start=$(date +%s)
  timeout ${2:-1500} yosys-smtbmc -s z3 -t $D ext_dual$dual.smt2 > bmc_ext_dual${dual}_d$D.log 2>&1
  rc=$?
  echo "dual=$dual depth=$D exit=$rc secs=$(( $(date +%s) - start )) $(tr '\r' '\n' < bmc_ext_dual${dual}_d$D.log | grep -aoE 'Status: [A-Z]+|Assert failed[^#]{0,100}|Checking assertions in step [0-9]+' | tail -1)"
done
