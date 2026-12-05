#!/bin/bash
cd "$(dirname "$0")/$1"
yosys -q -p "read_rtlil model/design.il; async2sync; chformal -lower; sim -r engine_0/trace_aiw.yw -vcd engine_0/cex.vcd -w" > /dev/null 2>&1
ls -la engine_0/cex.vcd
