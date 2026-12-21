set -eu
cd ~/fv2_asic
name=${2##*/}
mkdir "$name"
cp "$1"/*.eqy "$1"/driver.py "$1"/state.py "$1"/equiv.py "$name/"
case "$3" in equiv_*) prog="equiv.py ${3#equiv_}";; *) prog="driver.py $3";; esac
trap 'for f in inputs.json summary.json driver.log setup.log counts.json equiv.ys status_make.txt status_simple.txt status_final.txt yosys.log; do if test -f "$name/$f"; then cp "$name/$f" "$2/"; fi; done' EXIT
docker run --rm --network none --pull never -u "$(id -u):$(id -g)" -v "$PWD:/work:ro" -v "$PWD/$name:/job" -w /job \
 ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302 \
 python3 -u $prog > "$name/driver.log" 2>&1 || { tail "$name/driver.log"; exit 1; }
tail "$name/driver.log"
