#!/bin/bash
{ # whole script in one group: bash parses it before running, so edits during a run cannot shift it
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
sed 's|v1_zmmul_p/control_fsm|h2t/h2t_csr.sv /v2/rtl/h2t/h2t_div.sv /v2/rtl/h2t/h2t_pmp.sv /v2/rtl/h2t/control_fsm|;s|/v2/verify/rvfi/fault_v|fault_v|;s|/v2/verify/rvfi/build/fv2.v|fv2_cpu_tap_flat.v|' "$r/elab_tap.ys" > elab.ys
cp "$r/checks.cfg" .
# H2T-2: MUL* and DIV/REM checked with riscv-formal ALTOPS (fault_v_cpu.sv, h2t_div.sv); FV_MUTANT=div|mul adds a bit-flip mutant.
sed -i '/^- insn_(div|divu|rem|remu)_ch0$/d;s/^`define RISCV_FORMAL_ALIGNED_MEM$/&\n`define RISCV_FORMAL_ALTOPS/' checks.cfg
defs="-D RISCV_FORMAL_ALTOPS"
if [ "${FV_MUTANT:-}" = div ]; then defs="$defs -D FV_MUTANT_DIV"; fi
if [ "${FV_MUTANT:-}" = mul ]; then defs="$defs -D FV_MUTANT_MUL"; fi
sed -i "s|^read_slang |read_slang $defs |" elab.ys
grep -q RISCV_FORMAL_ALTOPS checks.cfg && grep -q "read_slang -D RISCV_FORMAL_ALTOPS" elab.ys
# H2T-2's indexed PMP register writes elaborate to $bwmux, which write_verilog cannot express: map it to gates first.
sed -i 's|^write_verilog |techmap t:$bwmux; opt_clean\nwrite_verilog |' elab.ys
grep -q 'techmap t:\$bwmux' elab.ys
sed "s/if (reset || retire_valid)/if (reset || retire_valid || state==0)/;s/\.clk(clock)/.reject_data(1'b0),.msip(1'b0),.mtip(1'b0),.meip(1'b0),.mtime(64'b0),.clk(clock)/" "$r/rvfi_wrapper.sv" > rvfi_wrapper.sv
dk python3 tap.py
if [ "$mode" = csr ]; then dk python3 /v2/verify/h2t/formal_csr.py; fi
dk yosys -q -l elab.log elab.ys
if [ "$mode" = formal ]; then
    # PC checks require exception packets. Run both via the CSR wrapper.
    sed -i '/^pc_fwd\|^pc_bwd/d' checks.cfg
fi
dk python3 ../../checks/genchecks.py
dk python3 /v2/verify/rvfi/strip_skip.py
cp *.sv *.cfg *.ys elab.log "$out/"
cat > pool.sh <<'EOF'
cd checks
mode=$1
shift
if [ "$#" -eq 0 ]; then set -- *.sby; fi
jobs=3
for f in "$@"; do
  while [ "$(jobs -rp | wc -l)" -ge "$jobs" ]; do wait -n; done
  ( timeout 1200 sby -f "$f" > "$f.log" 2>&1
    echo "$f exit=$? $(grep -a 'DONE (' "$f.log" | tail -1)" | tee -a ../results.txt ) &
done
wait
EOF
shift 2
dk bash pool.sh "$mode" "$@"
cp checks/*.log checks/*.sby results.txt "$out/"
count=$#
if [ "$count" = 0 ]; then count=$(ls checks/*.sby | wc -l); fi
test "$(grep -c 'DONE (PASS' results.txt)" -eq "$count"
exit
}
