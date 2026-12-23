#!/bin/bash
# all.sh <repo v2> <sources: folder with h2t/, debug/ and chip/> <work> <openocd> <gdb>    everything of this item except the H2T suites
set -euo pipefail
P=$1/p9 S=$2 W=$3 OCD=$4 GDB=$5; C=$P/cosim D=$P/debug; rm -rf "$W"; mkdir -p "$W"; cd "$W"
bash $C/build.sh $S/h2t $W/h2t & a=$!; bash $C/build.sh $S/debug $W/debug +define+P9_DEBUG & b=$!
bash $P/synth.sh $W/synth 40 h2t=$S/h2t debug=$S/debug module=$S/debug:debug_dm jtag=$S/debug:debug_dtm > synth.txt & e=$!
bash $D/bench/build.sh $S/chip $W/chip; wait $a; wait $b
python3 -I $D/bench/directed_program.py directed.txt; $W/chip/directed directed.txt > directed.jsonl || true
g=(); for h in 1 2 5; do python3 -I $D/gdb/session.py $W/chip/serve $OCD $GDB $W/gdb$h $h > gdb$h.txt & g+=($!); done     # clock cycles per half period of TCK
for x in "${g[@]}"; do wait $x || true; done
python3 -I $C/lockstep.py same $W/h2t $W/debug 1 600 8 > same.json
halts() { python3 -I $D/bench/halt_program.py $1 h$1.txt; timeout 400 $W/chip/halts h$1.txt $1 500 > halts$1.json || true; }
export -f halts; export D W; seq 101 148 | xargs -P 12 -I{} bash -c 'halts {}'
wait $e
python3 -I $D/mutants.py $S/chip $W/mut 60 > mutants.txt || true
echo ALL_DONE
