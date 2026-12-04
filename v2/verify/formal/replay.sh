#!/bin/bash
# Replay an ABC witness (engine_0/trace.aiw) with yosys sim and print the failing assertion (no yices in the image).
cd "$(dirname "$0")/$1"
[ -f engine_0/trace_aiw.yw ] || yosys-witness aiw2yw engine_0/trace.aiw model/design_aiger.ywa engine_0/trace_aiw.yw >/dev/null
yosys -q -p "read_rtlil model/design.il; async2sync; chformal -lower; sim -r engine_0/trace_aiw.yw -assert -w" 2>&1 | grep -aiE 'assert|fail|error' | head -3
