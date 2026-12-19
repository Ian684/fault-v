#!/bin/bash
# k4 ECO round 1: clear the nets around the two remaining iter-36 violation clusters, then bounded DRT.
set -e
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
E=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/eco; I=$HOME/fv2_asic/ppa/$PPA/p860x590k4
mkdir -p $I/eco
bash $E/make_clear_list.sh p860x590k4 inputs/drt_iter36_frozen.odb eco/clear_a.txt 985 2365 1050 2440
bash $E/make_clear_list.sh p860x590k4 inputs/drt_iter36_frozen.odb eco/clear_b.txt 878 1900 910 1928
sort -u $I/eco/clear_a.txt $I/eco/clear_b.txt > $I/eco/clear_r1.txt; wc -l < $I/eco/clear_r1.txt
bash $E/run_eco_h2.sh p860x590k4 1 inputs/drt_iter36_frozen.odb eco/clear_r1.txt 24
