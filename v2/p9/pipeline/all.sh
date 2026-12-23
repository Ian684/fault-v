#!/bin/bash
# all.sh <repo v2> <sources: folder with h2t/ and pipeline/ from verilator_copy> <work>    lock-step, broken copies, synthesis (5 minutes)
set -euo pipefail
P=$1/p9 S=$2 W=$3; C=$P/cosim; rm -rf "$W"; mkdir -p "$W"; cd "$W"
bash $C/build.sh $S/h2t $W/h2t & a=$!; CXXDEFS=-DPIPELINED bash $C/build.sh $S/pipeline $W/pipeline +define+P9_PIPELINE & b=$!
export ABC_START='strash; dch -f'                                 # ABC crashes on the pipelined core in dch after ifraig and scorr
for t in 40 12 8; do bash $P/synth.sh $W/synth$t $t h2t=$S/h2t pipeline=$S/pipeline > synth$t.txt & done
wait $a; wait $b
python3 -I $C/lockstep.py $W/h2t h2t 1 400 > h2t.json          # the model on H2T
python3 -I $C/lockstep.py $W/pipeline pipeline 1 3000 > random.json
wait
python3 -I $C/mutants.py pipeline $S/pipeline $W/mut 150 > mutants.txt || true
echo ALL_DONE
