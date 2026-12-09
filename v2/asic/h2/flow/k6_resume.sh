#!/usr/bin/env bash
# Resume p860x590k6 (k5 keep-outs + the 10 top-corner keep-outs) from the place stage. Its first place attempt was
# stopped by hand; that partial run is kept as runs/h2_place_stopped1 and logs/place_stopped1.log.
# Reason (2026-12-09): k5's antenna re-route plateaued at ~1,469 DRT violations, ~1,300 of them in a 70x40 um box at
# the top-right corner of dmem banks[2] (1663, 2306), which k6's keep-out "1640 2291 1735 2367" covers.
set -uo pipefail
F=$(cd "$(dirname "$0")" && pwd); I=${FV2_ASIC_ROOT:-$HOME/fv2_asic}/ppa/h2/p860x590k6
[ -e "$I/runs/h2_place" ] && mv "$I/runs/h2_place" "$I/runs/h2_place_stopped1"
[ -e "$I/logs/place.log" ] && mv "$I/logs/place.log" "$I/logs/place_stopped1.log"
for s in place late rules route; do echo "== $s $(date -u +%FT%TZ)"; bash "$F/run_h2.sh" p860x590k6 "$s" || exit 1; done
echo "== done"
