#!/bin/bash
# Run a command in the LibreLane image with the ASIC workspace mounted at /work (read-write).
R=${FV2_ASIC_ROOT:-$HOME/fv2_asic}
image='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
docker run --rm ${FV2_PPA:+-e FV2_PPA} ${FV2_TOP:+-e FV2_TOP} --user "$(id -u):$(id -g)" --memory=${FV2_MEM:-6000m} --cpus=${FV2_CPUS:-4} \
  -v "$R:/work" -v "$(cd "$(dirname "$0")" && pwd):/so" -w /work "$image" "$@"
