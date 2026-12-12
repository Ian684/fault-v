#!/usr/bin/env bash
# G9 sliding-window density screen for an H2 implementation, H1 method (H2 copy check_sliding_density_h2.py of W24 closure_c/scripts/check_sliding_density_die.py
# sha256 9a9272aa…; only change: absent fill layers measured on base shapes). LibreLane's KLayout.Density is skipped for sky130A
# (KLAYOUT_DENSITY_RUNSET unset), so this replaces it. The streamed GDS already holds the fill; it is passed as both inputs.
# Usage: run_density.sh <impl> <tag>
set -uo pipefail
I=$HOME/fv2_asic/ppa/h2/$1; T=$2; R=/work/ppa/h2/$1/signoff/$T/runs/$T
image='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
A=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/signoff/check_sliding_density_h2.py
mkdir -p $I/signoff/$T/density
GDS=$R/2-klayout-streamout/fault_v_asic_top.gds; DEF=$R/1-openroad-fillinsertion/fault_v_asic_top.def
docker run --rm --user 1000:1000 --memory=6000m --cpus=2 -e PYTHONDONTWRITEBYTECODE=1 -v $HOME/fv2_asic:/work -v /mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/signoff:/so:ro -w /work \
  "$image" python3 /so/check_sliding_density_h2.py $GDS $GDS /work/ppa/h2/$1/signoff/$T/density/sliding_density.json $DEF \
  > $I/signoff/logs/${T}_density_die.log 2>&1
rc=$?; echo "DENSITY_DIE_END rc=$rc $(tail -n 1 $I/signoff/logs/${T}_density_die.log)"
exit $rc
