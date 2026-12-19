#!/usr/bin/env bash
# G9 sliding-window density screen for an H2 implementation, H1 method (H2 copy check_sliding_density_h2.py of W24 closure_c/scripts/check_sliding_density_die.py
# sha256 9a9272aa…; only change: absent fill layers measured on base shapes). LibreLane's KLayout.Density is skipped for sky130A
# (KLAYOUT_DENSITY_RUNSET unset), so this replaces it. The streamed GDS already holds the fill; it is passed as both inputs.
# Usage: run_density.sh <impl> <tag>
set -uo pipefail
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
S=$(cd "$(dirname "$0")" && pwd) || exit 1
R=${FV2_ASIC_ROOT:-$HOME/fv2_asic}
I=$R/ppa/$PPA/$1; T=$2; W=/work/ppa/$PPA/$1/signoff/$T
image='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
mkdir -p "$I/signoff/$T/density" "$I/signoff/logs" || exit 1
log=$I/signoff/logs/${T}_density_die.log
GDS=$W/runs/$T/2-klayout-streamout/$TOP.gds; DEF=$W/runs/$T/1-openroad-fillinsertion/$TOP.def
docker run --rm ${FV2_PPA:+-e FV2_PPA} ${FV2_TOP:+-e FV2_TOP} --user 1000:1000 --memory=6000m --cpus=2 -e PYTHONDONTWRITEBYTECODE=1 -v "$R:/work" -v "$S:/so:ro" -w /work \
  "$image" python3 /so/check_sliding_density_h2.py "$GDS" "$GDS" "$W/density/sliding_density.json" "$DEF" \
  > "$log" 2>&1
rc=$?; echo "DENSITY_DIE_END rc=$rc $(tail -n 1 "$log")"
exit $rc
