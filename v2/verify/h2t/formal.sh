#!/bin/bash
set -euo pipefail
out=$1
mode=$2
v2=$(cd "$(dirname "$0")/../.." && pwd)
rf=$HOME/fv2_tools/riscv-formal
img=ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302
work=$(mktemp -d)
mkdir -p "$work/cores/h2t"
cp -r "$rf"/{checks,insns} "$work/"
cd "$work/cores/h2t"
exec > >(tee "$out/formal.log") 2>&1
echo "$work" "$img"
git -C "$rf" rev-parse HEAD
sha256sum ../../checks/*.* ../../insns/*.v > "$out/rf.sha256"
dk() {
    docker run --pull=never --network none --rm --memory=6000m --cpus=8 --user "$(id -u):$(id -g)" \
        -v "$v2:/v2:ro" -v "$work:/rf" -w /rf/cores/h2t "$img" "$@"
}
r=$v2/verify/rvfi
sed "s|pathlib.Path(__file__).resolve().parents\[2\]|pathlib.Path('/v2')|;s|v1_zmmul_p|h2t|" "$r/make_tap_cpu.py" > tap.py
sed 's|v1_zmmul_p/control_fsm|h2t/h2t_csr.sv /v2/rtl/h2t/control_fsm|;s|/v2/verify/rvfi/fault_v|fault_v|;s|/v2/verify/rvfi/build/fv2.v|fv2_cpu_tap_flat.v|' "$r/elab_tap.ys" > elab.ys
cp "$r/checks.cfg" .
sed "s/if (reset || retire_valid)/if (reset || retire_valid || state==0)/;s/\.clk(clock)/.reject_data(1'b0),.msip(1'b0),.mtip(1'b0),.meip(1'b0),.mtime(64'b0),.clk(clock)/" "$r/rvfi_wrapper.sv" > rvfi_wrapper.sv
dk python3 tap.py
if [ "$mode" = csr ]; then dk python3 /v2/verify/h2t/formal_csr.py; fi
dk yosys -q -l elab.log elab.ys
dk python3 ../../checks/genchecks.py
dk python3 /v2/verify/rvfi/strip_skip.py
cp *.sv *.cfg *.ys elab.log "$out/"
cat > pool.sh <<'EOF'
cd checks
for f in *.sby; do
  while [ "$(jobs -rp | wc -l)" -ge 7 ]; do wait -n; done
  ( timeout 300 sby -f "$f" > "$f.log" 2>&1
    echo "$f exit=$? $(grep -a 'DONE (' "$f.log" | tail -1)" | tee -a ../results.txt ) &
done
wait
EOF
dk bash pool.sh
cp checks/*.log checks/*.sby results.txt "$out/"
test "$(grep -c 'DONE (PASS' results.txt)" -eq "$(ls checks/*.sby | wc -l)"
