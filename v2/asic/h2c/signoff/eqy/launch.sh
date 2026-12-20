#!/usr/bin/env bash
set -eu
cd ~/fv2_asic
name=${2##*/}
mkdir "$name"
cp "$1/driver.py" "$name/"
collect() {
    for f in inputs.json counts.json summary.json driver.log equiv.ys boot_cell.txt status_make.txt status_simple.txt status_final.txt yosys.log; do
        if test -f "$name/$f"; then cp "$name/$f" "$1/"; fi
    done
    tail "$name/driver.log"
}
trap 'collect "$2"' EXIT
docker run --rm --network none --pull never -u "$(id -u):$(id -g)" \
    -v "$PWD:/work:ro" -v "$PWD/$name:/job" -w /job \
    ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302 \
    python3 -u driver.py "$4" "$3" > "$name/driver.log" 2>&1
