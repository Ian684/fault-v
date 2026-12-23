#!/bin/bash
# prove.sh <repo v2> <work> <gated name> [plain name, default cg0] : plain = gated for every next state and output (ABC cec), and the control must fail
set -eu; V2=$1 W=$2 G=$3 P=${4:-cg0}; cd "$W"; rm -rf proof_$G; mkdir proof_$G
python3 -I "$V2/p9/clockgate/cut.py" $P.sta.v $G.sta.v proof_$G lib.lib
run() { docker run --rm --user $(id -u):$(id -g) --memory=8000m -v "$W:/w" -w /w/proof_$G sha256:62371fe7 "$@"; }
want=$(wc -l < proof_$G/names.txt)
for n in gated gated_bad; do run timeout 3000 yosys-abc -c "read_blif plain_cut.blif; strash; print_stats; read_blif ${n}_cut.blif; strash; print_stats; cec -T 2800 plain_cut.blif ${n}_cut.blif" > proof_$G/$n.cec 2>&1 & done; wait
cd proof_$G; for n in gated gated_bad; do echo "== $n"; grep -vE "^$|ABC command" $n.cec | cut -c1-160; done
[ "$(grep -cE "/ *$want " gated.cec)" = 2 ] && grep -q "Networks are equivalent" gated.cec && grep -q "NOT EQUIVALENT" gated_bad.cec && echo "PROVED: $want outputs, control found" || { echo "NOT PROVED"; exit 1; }
