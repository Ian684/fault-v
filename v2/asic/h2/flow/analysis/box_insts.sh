img='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
R=$HOME/fv2_asic; A=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2/asic/h2/flow/analysis
odb=$(cd $R && ls ppa/h2/$1/runs/$2/final/odb/*.odb)
docker run --rm --memory=6000m --user "$(id -u):$(id -g)" -v "$R:/work" -v "$A:/a" -e ODB=/work/$odb -e BOX="$3" "$img" \
  openroad -exit -no_init /a/box_insts.tcl 2>&1 | grep -E '^IN|^count' | cat
