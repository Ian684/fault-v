#!/bin/bash
# all.sh <repo v2> <sources: folder with h2t/ and smode/ from verilator_copy> <work> <riscv-arch-test> <spike>    everything of this item except the H2T suites
set -euo pipefail
P=$1/p9 S=$2 W=$3; C=$P/cosim D=$P/smode; rm -rf "$W"; mkdir -p "$W"; cd "$W"
bash $C/build.sh $S/h2t $W/h2t & a=$!; bash $C/build.sh $S/smode $W/off +define+P9_SMODE & b=$!
bash $C/build.sh $S/smode $W/smode +define+P9_SMODE -GDMEM_BYTES="32'h8000" & c=$!
bash $P/synth.sh $W/synth 40 h2t=$S/h2t smode=$S/smode > synth.txt & e=$!
wait $a; wait $b; wait $c
python3 -I $D/directed.py $W/smode > directed.json
python3 -I $D/arch/run_arch.py $4 $5 $S/smode $W/arch > arch.txt
python3 -I $C/lockstep.py same $W/h2t $W/off 1 600 8 > same.json
python3 -I $C/lockstep.py $W/h2t h2t 1 400 > h2t.json
python3 -I $C/lockstep.py $W/smode smode 1 2000 > random.json
wait $e
python3 -I $C/mutants.py smode $S/smode $W/mut 80 > mutants.txt
echo ALL_DONE
