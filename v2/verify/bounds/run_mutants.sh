#!/bin/bash
# Negative control: every mutant must FAIL against the golden vectors.
cd "$(dirname "$0")"
for m in mutants/*.sv; do
  iverilog -g2012 -o m.vvp "$m" tb_margin_cert.sv 2>/dev/null
  printf '%s: ' "$m"; vvp -n m.vvp +VEC=vectors.txt +NSTEP=9619 | grep RESULT
done
iverilog -g2012 -o tb.vvp ../../rtl/bounds/fv2_margin_cert.sv tb_margin_cert.sv 2>/dev/null
printf 'ORIGINAL: '; vvp -n tb.vvp +VEC=vectors.txt +NSTEP=9619 | grep RESULT
