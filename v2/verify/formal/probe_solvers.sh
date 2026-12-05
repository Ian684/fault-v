#!/bin/bash
# Lists the formal solvers inside the LibreLane image (read-only probe).
img='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
echo "image=$img"
docker run --rm "$img" bash -c 'for s in yices-smt2 boolector bitwuzla z3 cvc5 yosys-abc yosys-smtbmc sby; do printf "%s: " $s; command -v $s || echo MISSING; done; yosys -V'
nproc; free -g | head -2
