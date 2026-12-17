#!/usr/bin/env bash
# Generate configs for the relaxed die-shrink candidates (run after copying impl scripts/inputs into each).
# The 80 um gap plan (impl/, pitches 764 / 497) failed global routing with overflow over the SRAMs.
set -euo pipefail
cd "$(dirname "$0")"
for c in cand_gap85x88:768:505 cand_gap88x92:771:509 cand_gap90x95:773:512; do
    IFS=: read -r n cp rp <<< "$c"
    sed -i 's/\r$//' "$n"/*.py "$n"/*.sh
    (cd "$n" && python3 make_configs.py "$cp" "$rp" | tr -d '\n'; echo)
done
