#!/usr/bin/env bash
# G9 dummy fill + fill gates for an H2 implementation: H1's W25 closure step 4 (W24 ppa/h1/cand_gap90x95/closure_c/
# run_h1_closure.sh), same scripts (copied here; check_full_fom_h2.py and ../check_sliding_density_h2.py read the die from
# the GDS prBoundary instead of the H0 extent), same controls (W24 week25_closure/controls, copied to signoff_assets).
# Input: the KLayout stream-out of signoff/<tag> (LibreLane FillInsertion adds filler cells only, no dummy metal/FOM).
# Usage (WSL): bash run_fill.sh <impl> <tag>     Progress: <impl>/signoff/<tag>/fill/chain.log, last line FILL_END ...
set -uo pipefail
impl=$1; tag=$2; R=$HOME/fv2_asic; I=$R/ppa/h2/$impl; W=/work/ppa/h2/$impl/signoff/$tag
image='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
H=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/signoff
A=$R/signoff_assets; C=/mnt/e/Codex/Fault_V_W24_Transfer/work/fault-v-asic/week25_closure/controls
for f in sky130A-GDS-dense-FOM-b.tech sky130_fill_interaction_tiled.drc; do [ -e $A/$f ] || cp $C/$f $A/$f; done
GDS=$W/runs/$tag/2-klayout-streamout/fault_v_asic_top.gds; DEF=$W/runs/$tag/1-openroad-fillinsertion/fault_v_asic_top.def
O=$I/signoff/$tag/fill; mkdir -p $O/reports; F=$W/fill; log=$O/chain.log
say() { echo "$(date -Is) $*" >> "$log"; }
dock() { local n=$1 m=$2; shift 2; docker run --rm --name "fv2h2-fill-$n" --user "$(id -u):$(id -g)" --memory=$m --cpus=2 \
         -e PYTHONDONTWRITEBYTECODE=1 -e FILL_TECH_FILE=/work/signoff_assets/sky130A-GDS-dense-FOM-b.tech \
         -v $R:/work -v $H:/so:ro -w $F "$image" "$@"; }
declare -A rc
say "start $impl $tag $(sha256sum $A/sky130A-GDS-dense-FOM-b.tech | cut -c1-16) $(sha256sum $A/sky130_fill_interaction_tiled.drc | cut -c1-16)"
if [ ! -s $O/final_fill/fault_v_asic_top_fill_pattern.gds.gz ]; then
    [ -e $O/final_fill ] && mv $O/final_fill $O/final_fill.partial.$(date +%s)
    dock gen 5000m python3 /so/fill/run_native_fill.py $GDS $F/final_fill > $O/fill_generation.log 2>&1; rc[gen]=$?
else rc[gen]=existing; fi
say "fill generation rc=${rc[gen]}"
dock chk 6000m bash -c "set -e
python3 /so/fill/repair_fom_fill.py $GDS final_fill/fault_v_asic_top_fill_pattern.gds.gz final_fill/fom_repaired.gds.gz reports/fom_repair.json
python3 /so/fill/repair_li_fill.py $GDS final_fill/fom_repaired.gds.gz final_fill/fill_repaired.gds.gz reports/li_repair.json
python3 /so/check_sliding_density_h2.py $GDS final_fill/fill_repaired.gds.gz reports/sliding_density.json $DEF
python3 /so/fill/check_dummy_grid.py final_fill/fill_repaired.gds.gz reports/dummy_grid.json
python3 /so/fill/canonicalize_fill.py final_fill/fill_repaired.gds.gz final_fill/canonical_fill.gds.gz
python3 /so/fill/compose_fill.py $GDS final_fill/canonical_fill.gds.gz final_fill/filled.gds.gz
python3 /so/fill/check_full_fom_h2.py $GDS final_fill/fill_repaired.gds.gz reports/fom_geometry.json" > $O/fill_checks.log 2>&1
rc[chk]=$?; say "fill checks rc=${rc[chk]} $(grep -a SLIDING_DENSITY_COMPLETE $O/fill_checks.log)"
docker run --rm --name fv2h2-fill-beol --user "$(id -u):$(id -g)" --memory=${BEOL_MEM:-7000m} --cpus=2 -v $R:/work -w $F "$image" \
    klayout -b -r /work/signoff_assets/sky130_fill_interaction_tiled.drc -rd input=$F/final_fill/filled.gds.gz \
    -rd top_cell=fault_v_asic_top -rd report=$F/reports/fill_beol.rdb > $O/fill_beol.log 2>&1
rc[beol]=$?; say "fill BEOL rc=${rc[beol]}"
say "FILL_END gen=${rc[gen]} chk=${rc[chk]} beol=${rc[beol]}"
