#!/bin/bash
# h2c_c4j ECO round 3 (2026-12-21). Round 2 (clear the 139 nets of r1 iter 41, 259 DRC) got worse: plateau 379 at
# iters 45-46. Both rounds' violations sit in the same two places (r1: 220 of 259 in x 1058..1151, y 2245..2412, the
# u_soc.u_dmem bank-data / m_req_wdata cells; 39 in x 1788..1811, y 1812..1832), all met1 Short / Metal Spacing.
# Same lesson as H2 k5r r3: the corner needs placement, not more DRT. So the best checkpoint stays r1 iter 41, and
# the placement ECO (place_eco.tcl) runs on it once per box (pad 2 sites, re-legalize within 25 um: at 10 um 26 of 667
# padded cells, all antenna diodes, found no site (DPL-0036); incremental GRT,
# clear the nets of every moved cell), then a bounded DRT round with no new diodes. No cell is added or removed.
set -e
export FV2_PPA=h2c FV2_TOP=fault_v_h2c_top
H=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/eco; I=$HOME/fv2_asic/ppa/h2c/h2c_c4j
docker stop -t 5 fv2h2-eco-r2 2>/dev/null || true
sleep 5; [ -e $I/eco/r2.exit ] || echo "stopped by hand at a plateau (379 at iters 45-46, worse than r1 259)" > $I/eco/r2.exit
in=inputs/eco_r1_drt_iter41_frozen.odb; mid=inputs/c4j_place_eco_r3a.odb; out=inputs/c4j_place_eco_r3b.odb
sha256sum $I/$in
[ -e $I/$out ] || {
  [ -e $I/$mid ] || bash $H/run_place_eco.sh h2c_c4j $in $mid eco/clear_r3a.txt 1055 2240 1160 2415 2 25 25
  [ -s $I/$mid ] || { echo "placement ECO a wrote no odb"; exit 1; }
  bash $H/run_place_eco.sh h2c_c4j $mid $out eco/clear_r3b.txt 1780 1805 1818 1840 2 25 25
}
[ -s $I/$out ] || { echo "placement ECO b wrote no odb"; exit 1; }
R1=$I/runs/h2_eco_r1/01-openroad-detailedrouting/$FV2_TOP.drc-41.rpt
{ cat $I/eco/clear_r3a.txt $I/eco/clear_r3b.txt; grep -oE 'net:[^ ]+' $R1 | sed 's/^net://'; } | sort -u > $I/eco/clear_r3.txt
echo "nets to clear: a $(wc -l < $I/eco/clear_r3a.txt) b $(wc -l < $I/eco/clear_r3b.txt) union $(wc -l < $I/eco/clear_r3.txt)"
sha256sum $I/$mid $I/$out
FV2_MEM=${1:-7000m} bash $H/run_eco_h2.sh h2c_c4j 3 $out eco/clear_r3.txt 64 0
