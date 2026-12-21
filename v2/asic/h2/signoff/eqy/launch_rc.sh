set -eu
rtl=$(realpath "$1/../../../../rtl")
cd ~/fv2_asic
name=${2##*/}
mkdir "$name"
cp "$1/rc_cec.py" "$name/"
collect() {
    for f in inputs.json driver.log counts.json mapping.tsv before_rename.tsv unmatched_gold.txt unmatched_gate.txt results.tsv gold.ys gate.ys cex*.json; do
        for path in "$name"/$f; do
            if test -f "$path"; then cp "$path" "$2/"; fi
        done
    done
}
trap 'collect "$@"' EXIT
docker run --rm --memory=5000m --memory-swap=5000m --network none --pull never \
    -u "$(id -u):$(id -g)" -v "$PWD:/work:ro" -v "$rtl:/rtl:ro" -v "$PWD/$name:/job" -w /job \
    ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302 \
    python3 -u rc_cec.py "$3" > "$name/driver.log" 2>&1 || { tail "$name/driver.log"; exit 1; }
tail "$name/driver.log"
