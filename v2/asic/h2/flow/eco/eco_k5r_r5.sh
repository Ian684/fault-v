#!/bin/bash
# k5r round 5: r4 (resume of r1 iter 30, no watcher) went 107 -> 7 by iter 47 and stayed at 7 for iters 47-59; WSL was
# restarted during iter 60 (host reboot), so iter 59 (7 violations, sha256 54073aa4...) is the best checkpoint. All 7 are
# met1/met2 Shorts inside 1663..1687 x 2306..2321 um (the dmem banks[2] corner hotspot) and name 12 nets. r2 cleared 66 nets
# at once and got worse; here only those 12 are cleared, nothing else changes, no new diodes, no plateau watcher.
set -e
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
E=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/eco; I=$HOME/fv2_asic/ppa/$PPA/p860x590k5r
R=$I/runs/h2_eco_r4/01-openroad-detailedrouting
in=inputs/eco_r4_drt_iter59_frozen.odb
cp -n $R/drt_iter59.odb $I/$in; sha256sum $R/drt_iter59.odb $I/$in
grep -oE 'net:[^ ]+' $R/$TOP.drc-59.rpt | sed 's/^net://' | sort -u > $I/eco/clear_r5.txt
echo "violations $(grep -c 'violation type' $R/$TOP.drc-59.rpt), nets $(wc -l < $I/eco/clear_r5.txt)"
ECO_ROUTE_RUN=h2b_route FV2_MEM=${1:-7000m} bash $E/run_eco_h2.sh p860x590k5r 5 $in eco/clear_r5.txt 64 0
