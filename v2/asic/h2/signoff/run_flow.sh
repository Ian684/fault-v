#!/usr/bin/env bash
# One LibreLane custom-flow run for the H2 signoff (H1 run_flow_b.sh pattern, pinned image).
# Usage (WSL): bash run_flow.sh <impl> <tag> <config.json> <state.json> [cli.py] [memory] [cpus]
#   config/state are paths relative to the impl dir; cli.py defaults to the unmodified LibreLane entry point.
# Run directory: <dir of config>/runs/<tag> (LibreLane's design dir); log/exit: <impl>/signoff/logs/<tag>.{log,exit}.
# Refuses to rerun a tag.
set -uo pipefail
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
S=$(cd "$(dirname "$0")" && pwd); R=${FV2_ASIC_ROOT:-$HOME/fv2_asic}
impl=$1; tag=$2; config=$3; state=$4; cli=${5:-/so/plain_cli.py}; mem=${6:-8000m}; cpus=${7:-4}
I=$R/ppa/$PPA/$impl; WD=/work/ppa/$PPA/$impl
[[ "$tag" =~ ^[a-z0-9_]+$ ]] || { echo "bad tag"; exit 1; }
cd "$I"; mkdir -p signoff/logs
if [ -e "$(dirname "$config")/runs/$tag" ] || [ -e "signoff/logs/$tag.exit" ]; then echo "$tag already ran"; exit 1; fi
image='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
docker run --rm ${FV2_PPA:+-e FV2_PPA} ${FV2_TOP:+-e FV2_TOP} --name "fv2h2-so-$tag" --user "$(id -u):$(id -g)" --memory="$mem" --cpus="$cpus" \
    -e PYTHONDONTWRITEBYTECODE=1 -v "$R:/work" -v "$S:/so:ro" -w "$WD" "$image" \
    python3 "$cli" --pdk-root /work/pdk --pdk sky130A --scl sky130_fd_sc_hd \
    --with-initial-state "$WD/$state" --run-tag "$tag" "$WD/$config" > "signoff/logs/$tag.log" 2>&1
rc=$?
printf '%s\n' "$rc" > "signoff/logs/$tag.exit"
exit "$rc"
