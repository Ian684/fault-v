#!/bin/bash
{   # hard.sh <work> <seconds> <name=cores/pipeline/checks/<check> folder of run.sh> ...    checks on which bmc3 is too slow, 15 minutes
# The model that sby made (design_aiger.aig), unrolled to the same 33 frames by the ABC of the tool image, solved with CaDiCaL 2.2.0 from the same
# image. One JSON line each: UNSAT = no counterexample, the check passes; SAT = it fails.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd) work=$1 limit=$2; shift 2
img=ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302
rm -rf "$work"; mkdir -p "$work"; cd "$work"
docker run --pull=never --rm --network none "$img" bash -c 'cat /nix/store/*-cadical-2.2.0-lib/lib/libcadical.a' > libcadical.a
gcc -O2 -w -o cadical "$here/cadical.c" libcadical.a -lstdc++ -lm
one() { n=${1%%=*} d=${1#*=}; cp "$d/model/design_aiger.aig" "$n.aig"
    docker run --pull=never --rm --network none --memory=4000m --user "$(id -u):$(id -g)" -v "$work:/w" -w /w "$img" yosys-abc -c \
        "read_aiger $n.aig; fold; strash; scorr; dc2; frames -i -F 33; strash; orpos; print_stats; write_cnf $n.cnf" > "$n.abc.log" 2>&1
    s=$SECONDS; timeout "$limit" ./cadical "$n.cnf" stabilize=0 walk=0 > "$n.txt" || true
    echo "{\"name\": \"$n\", \"check\": \"$(basename "$d")\", \"netlist\": \"$(sha256sum "$d/../../fv2_cpu_tap_flat.v" | cut -d' ' -f1)\", \"cnf\": \"$(sha256sum "$n.cnf" | cut -d' ' -f1)\", \"seconds\": $((SECONDS-s)), \"answer\": \"$(grep -oE '(UNSAT|SAT|UNKNOWN)$' "$n.txt" || echo none)\"}"; }
for a in "$@"; do one "$a" & done | tee result.txt
exit; }
