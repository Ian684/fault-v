#!/bin/bash
# k5r round 4: r2 (clear 66 named nets) plateaued at 226 and r3 (placement ECO, 104 cells moved, 194 nets cleared) at 289,
# so r1 iter 30 (107) stays the best checkpoint. r2's own trend (818, 818, 818 -> 742 -> 372) shows native DRT can drop
# again after a 3-iteration flat stretch, and r1 was stopped by the plateau watcher at 108, 108, 107. So resume r1 iter 30
# with nothing cleared, no new diodes, and NO plateau watcher: the full bounded 64 iterations.
set -e
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
E=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/eco; I=$HOME/fv2_asic/ppa/$PPA/p860x590k5r
in=inputs/eco_r1_drt_iter30_frozen.odb; : > $I/eco/clear_none.txt
sha256sum $I/$in
ECO_ROUTE_RUN=h2b_route FV2_MEM=${1:-7000m} bash $E/run_eco_h2.sh p860x590k5r 4 $in eco/clear_none.txt 64 0
