img='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
docker run --rm -i "$img" bash -s "$@" <<'IN'
d=$(python3 -c "import librelane,os;print(os.path.dirname(librelane.__file__))")
grep -rn -i -E "$1" $d/steps/*.py $d/scripts/openroad/*.tcl $d/scripts/openroad/common/*.tcl 2>/dev/null | cut -c1-220 | head -60
IN
