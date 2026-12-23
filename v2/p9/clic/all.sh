#!/bin/bash
# all.sh <repo v2> <sources: folder with h2t/ and clic/ from verilator_copy> <work>    everything of this item except the H2T suites, about 4 minutes
set -euo pipefail
P=$1/p9 S=$2 W=$3; C=$P/cosim; rm -rf "$W"; mkdir -p "$W"; cd "$W"
bash $C/build.sh $S/h2t $W/h2t & a=$!; bash $C/build.sh $S/clic $W/clic +define+P9_CLIC & b=$!
soc() { mkdir -p soc_$1; cp $S/$1/* $P/clic/tb_latency.sv soc_$1/; (cd soc_$1; verilator --binary --timing -O3 --x-assign fast --top-module tb_latency -Wno-fatal -Wno-lint --Mdir obj -j 4 -o ../sim $(cat files.f) tb_latency.sv > log 2>&1); }
soc h2t & c=$!; soc clic & d=$!
bash $P/synth.sh $W/synth 40 h2t=$S/h2t clic=$S/clic > synth.txt & e=$!
wait $a; wait $b; wait $c; wait $d
python3 -I $P/clic/directed.py $W/clic > directed.json
python3 -I $P/clic/latency.py $W/lat $W/soc_h2t/sim $W/soc_clic/sim > latency.txt
python3 -I $C/lockstep.py same $W/h2t $W/clic 1 600 8 > same.json
python3 -I $C/lockstep.py $W/h2t h2t 1 400 > h2t.json
python3 -I $C/lockstep.py $W/clic clic 1 2000 > random.json
wait $e
python3 -I $C/mutants.py clic $S/clic $W/mut 60 > mutants.txt
echo ALL_DONE
