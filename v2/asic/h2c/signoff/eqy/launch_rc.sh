#!/bin/bash
# launch_rc.sh <this dir> <receipt dir or -> <case> <netlist relative to ~/fv2_asic>
set -eu
v2=$(realpath "$1/../../../..")
cd ~/fv2_asic
if [ "$2" = - ]; then name=h2c_rc_$3_$(date +%H%M%S); else name=${2##*/}; fi
mkdir "$name"
cp "$1/rc_h2c.py" "$1/private.json" "$v2/asic/h2/signoff/eqy/rc_cec.py" "$name/"
r=$(dirname "$4")/renamed.json; [ ! -e "$r" ] || cp "$r" "$name/"   # flops renamed by a resize, written beside the netlist
collect() {
    [ "$2" = - ] || for f in inputs.json private.json renamed.json driver.log counts.json mapping.tsv before_rename.tsv unmatched_gold.txt unmatched_gate.txt results.tsv gold.ys gate.ys; do
        if test -f "$name/$f"; then cp "$name/$f" "$2/"; fi
    done
    [ "$2" = - ] || cp "$name"/cex*.json "$2/" 2>/dev/null || true
}
trap 'collect "$@"' EXIT
docker run --rm --name "fv2h2c-eqy-$3" --memory=11g --memory-swap=11g --cpus=5 --network none --pull never \
    -u "$(id -u):$(id -g)" -v "$PWD:/work:ro" -v "$v2:/v2:ro" -v "$PWD/$name:/job" -w /job \
    ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302 \
    python3 -u rc_h2c.py "$3" "$4" > "$name/driver.log" 2>&1 || { tail "$name/driver.log"; exit 1; }
echo "$name"; tail "$name/driver.log"
