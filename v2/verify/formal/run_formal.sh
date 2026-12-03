#!/bin/bash
# BMC with yosys 0.33 + yosys-smtbmc + z3 (native WSL). Usage: run_formal.sh <depth>
cd "$(dirname "$0")"
D=${1:-40}
for dual in 1 0; do
  yosys -q -l yosys_dual$dual.log -p "read_verilog -sv -formal ../../rtl/feed/fv2_dot_engine.sv fv2_dot_engine_formal.sv; chparam -set DUAL $dual fv2_dot_engine_formal; prep -top fv2_dot_engine_formal; async2sync; dffunmap; write_smt2 -wires engine_dual$dual.smt2" || { echo "YOSYS FAIL dual=$dual"; tail -5 yosys_dual$dual.log; continue; }
  timeout 3000 yosys-smtbmc -s z3 -t $D --dump-vcd cex_dual$dual.vcd engine_dual$dual.smt2 > bmc_dual$dual.log 2>&1
  echo "dual=$dual exit=$? $(grep -E 'Status|failed|PASSED' bmc_dual$dual.log | tail -2 | tr '\n' ' ')"
done
