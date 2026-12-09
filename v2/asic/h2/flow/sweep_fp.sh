#!/usr/bin/env bash
# G9 H2 floorplan sweep (H1 method: smallest die whose global route has zero overflow).
# Usage: bash sweep_fp.sh "<col> <row>" ["<col> <row>" ...]   (runs the given pitches one after another)
F=$(cd "$(dirname "$0")" && pwd)/run_h2.sh
for p in "$@"; do
    set -- $p; n=p${1}x${2}
    bash "$F" "$n" setup s1 "$1" "$2" && bash "$F" "$n" upto_grt
    echo "SWEEP $n rc=$?"
done
