#!/bin/bash
# Usage (WSL): bash run.sh <out dir> <period ns>
set -u
O=$1; T=$2; mkdir -p $O; H=$(cd "$(dirname "$0")" && pwd)
P=$HOME/fv2_asic/pdk/sky130/versions/8afc8346a57fe1ab7934ba5a6056ea8b43078e71/sky130A
NG=$HOME/fv2_tools/env/eda/bin/ngspice; echo "ngspice $NG $(sha256sum $NG | cut -c1-16)" > $O/tool.txt
python3 $H/mk_tb.py $P $T $O/tb.cir >> $O/tool.txt
( /usr/bin/time -v $NG -b $O/tb.cir > $O/ngspice.log 2>&1; echo $? > $O/exit.txt ) 2> $O/time.txt
grep -E "^d_r|^v_r" $O/ngspice.log > $O/meas.txt; cat $O/exit.txt $O/meas.txt; grep "Elapsed\|Maximum resident" $O/time.txt
