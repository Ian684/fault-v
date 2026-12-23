#!/bin/bash
# sim.sh <work> <case> <stream words> <gap> <cycle cap>
cd "$1/case_$2" && echo "i.hex d.hex $(wc -l < i.hex) $3 $4 $5" > args.txt && time timeout 900 ../sim 2>&1
