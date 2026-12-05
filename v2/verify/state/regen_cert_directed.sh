#!/bin/bash
# G6/E29: regenerate the directed certified-head sets (early certificates; abort check added for mutant s9).
cd "$(dirname "$0")"
PY=${PY:-/e/Codex/Fault_V2_Diamond/venv/Scripts/python.exe}
for d in 10000 20000 40000; do
  $PY gen_cert.py work_cd${d}_p1 1 0 work_directed_models/speech_b3plus_$d.json random --hop=256 --W=10 --hops=24 --full-every=6 --cancel-every=11 | cut -c1-220
done
$PY gen_cert.py work_cd20000_p4 4 0 work_directed_models/speech_b3plus_20000.json random --hop=256 --W=10 --hops=24 --full-every=6 --cancel-every=11 | cut -c1-220
$PY gen_cert.py work_cd20000_p1_c1 1 1 work_directed_models/speech_b3plus_20000.json random --hop=256 --W=10 --hops=24 --full-every=6 --cancel-every=11 | cut -c1-220
