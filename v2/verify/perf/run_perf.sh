#!/bin/bash
cd "$(dirname "$0")"
iverilog -g2012 -o tb.vvp ../../rtl/perf/fv2_perf.sv tb_perf.sv && printf 'ORIGINAL: ' && vvp -n tb.vvp | grep RESULT
for m in mutants/*.sv; do iverilog -g2012 -o m.vvp "$m" tb_perf.sv 2>/dev/null; printf '%s: ' "$m"; vvp -n m.vvp | grep RESULT; done
