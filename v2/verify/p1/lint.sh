#!/bin/bash
# P1: Verilator lint (-Wall, lint-only) of the H2 tape-out RTL set (asic/h2/sources.txt + SRAM blackbox), in the pinned
# LibreLane image. Writes v2/evidence/runs/p1_lint_<utc>_<commit>/ with meta.json, the full log and a warning summary.
# Usage (WSL): bash v2/verify/p1/lint.sh
set -u
R=$(cd "$(dirname "$0")/../../.." && pwd); V2=$R/v2
img='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
c=$(git -C $R rev-parse --short=7 HEAD); u=$(date -u +%Y%m%dT%H%M%SZ); O=$V2/evidence/runs/p1_lint_${u}_$c; mkdir -p $O
cp $HOME/fv2_asic/macros/blackbox.v $O/blackbox.v
files=$(sed 's|^|/v2/|' $V2/asic/h2/sources.txt | tr '\n' ' ')
docker run --rm -v $V2:/v2:ro -v $O:/o $img verilator --lint-only -Wall -Wno-DECLFILENAME -Wno-MULTITOP --top-module fault_v_asic_top \
  $files /o/blackbox.v > $O/lint.log 2>&1
echo $? > $O/exit.txt
grep -oE '%Warning-[A-Z_]+' $O/lint.log | sort | uniq -c | sort -rn > $O/summary.txt
grep -c '%Error' $O/lint.log > $O/errors.txt
python3 - "$O" "$(git -C $R rev-parse HEAD)" "$(git -C $R status --porcelain | tr '\n' ';')" <<'PY'
import json, sys, hashlib, pathlib
o, commit, dirty = sys.argv[1:]
src = [l.strip() for l in open(pathlib.Path(o).parents[2] / 'asic/h2/sources.txt') if l.strip()]
h = {s: hashlib.sha256(open(pathlib.Path(o).parents[2] / s, 'rb').read()).hexdigest() for s in src}
json.dump({"what": "P1 Verilator lint -Wall of the H2 RTL set", "commit": commit, "dirty": [d for d in dirty.split(';') if d],
  "command": "verilator --lint-only -Wall -Wno-DECLFILENAME -Wno-MULTITOP --top-module fault_v_asic_top <asic/h2/sources.txt> blackbox.v",
  "tool": "Verilator 5.044 in LibreLane image 02d50f25", "evidence_class": "SIM", "sources_sha256": h,
  "blackbox_sha256": hashlib.sha256(open(o + '/blackbox.v', 'rb').read()).hexdigest()}, open(o + '/meta.json', 'w'), indent=1)
PY
echo "$O"; cat $O/exit.txt $O/errors.txt; cat $O/summary.txt
