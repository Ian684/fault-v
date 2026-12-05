#!/bin/bash
# E20: elaborate the tap CPU, generate riscv-formal checks and run them in the pinned LibreLane image.
# Usage (WSL): bash run_rvfi.sh [make-target...]   (memory-capped to share WSL with a G9 route)
set -u
img='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
V2=/mnt/e/Codex/Fault_V2_Diamond/fault-v/v2; RF=$HOME/fv2_tools/riscv-formal; CORE=${FV2_CORE:-fv2}; C=$RF/cores/$CORE
ELAB=${FV2_ELAB:-/v2/verify/rvfi/elab_tap.ys}   # mutants: /v2/verify/rvfi/mutants/elab_<core>.ys
J=${FV2_RVFI_JOBS:-4}
mkdir -p "$C"
dk() { docker run --rm --memory=${FV2_RVFI_MEM:-4000m} --cpus=$J --user "$(id -u):$(id -g)" -v "$V2:/v2" -v "$RF:/rf" -w /rf/cores/$CORE "$img" "$@"; }
mkdir -p "$V2/verify/rvfi/build"
dk yosys -q -l /v2/verify/rvfi/build/elab_$CORE.log "$ELAB" || exit 1
cp "$V2/verify/rvfi/rvfi_wrapper.sv" "$V2/verify/rvfi/checks.cfg" "$C/"; cp "$V2/verify/rvfi/build/$CORE.v" "$C/fv2_cpu_tap_flat.v"
rm -rf "$C/checks"
dk python3 ../../checks/genchecks.py || exit 1
# abc bmc3 does not accept sby's 'skip' option (an optimization only: assertions are then checked at every step).
dk python3 /v2/verify/rvfi/strip_skip.py || exit 1
# No make in the image: bash job pool over the generated .sby files (or the names given as arguments).
cat > "$C/pool.sh" <<'POOL'
#!/bin/bash
cd checks
J=$1; T=$2; shift 2
if [ $# -gt 0 ]; then names="$*"; else names=""; for f in *.sby; do names="$names ${f%.sby}"; done; fi
for n in $names; do
  while [ "$(jobs -rp | wc -l)" -ge "$J" ]; do wait -n; done
  ( s=$(date +%s); timeout "$T" sby -f "$n.sby" > "$n.log" 2>&1; e=$?
    echo "$n exit=$e secs=$(( $(date +%s) - s )) $(grep -aE 'DONE \(' "$n.log" | tail -1 | grep -oE 'DONE.*')" >> ../results.txt ) &
done
wait
POOL
dk bash /rf/cores/$CORE/pool.sh "$J" "${FV2_RVFI_TIMEOUT:-7200}" "$@"
echo "run_done"
