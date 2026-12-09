img='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
docker run --rm -i "$img" bash -s <<'IN'
d=$(python3 -c "import librelane,os;print(os.path.dirname(librelane.__file__))")
sed -n 1120,1145p $d/steps/openroad.py
grep -n -i "obstruction" $d/scripts/openroad/floorplan.tcl $d/scripts/openroad/common/*.tcl | head
IN
