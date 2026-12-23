#!/bin/bash
# run.sh <repo v2> <work> <mode insn|csr|pc> <jobs> <seconds per check> [mutant: old text ;; new text] [check]    riscv-formal on the pipelined core (WSL, docker)
{                                                                 # read as a whole, so that a change of this file cannot disturb a run
set -euo pipefail
v2=$1 work=$2 mode=$3 jobs=$4 limit=$5 mutant=${6:-} only=${7:-}; rf=$HOME/fv2_tools/riscv-formal
img=ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302
rm -rf "$work"; mkdir -p "$work/cores/pipeline"; cp -r "$rf"/{checks,insns} "$work/"; cd "$work/cores/pipeline"
dk() { docker run --pull=never --network none --rm --memory=6000m --cpus="$jobs" --user "$(id -u):$(id -g)" -v "$v2:/v2:ro" -v "$work:/rf" -w /rf/cores/pipeline "$img" "$@"; }
dk python3 /v2/p9/pipeline/formal/prepare.py /v2 "$mode"
[ -z "$mutant" ] || python3 - "$mutant" <<'P'
import sys; from pathlib import Path
a, b = (v.strip() for v in sys.argv[1].split(";;")); p = Path("fault_v_cpu_tap.sv"); t = p.read_text(); assert t.count(a) == 1; p.write_text(t.replace(a, b))
P
dk yosys -q -l elab.log elab.ys
[ "$mode" != insn ] || sed -i '/^pc_fwd\|^pc_bwd/d' checks.cfg      # the PC checks need the exception packets of the CSR wrapper
dk python3 ../../checks/genchecks.py > /dev/null
dk python3 /v2/verify/rvfi/strip_skip.py
cat > pool.sh <<'P'
cd checks; jobs=$1 limit=$2
ls ${3:-*}.sby | xargs -P "$jobs" -I{} sh -c "timeout $limit sby -f {} > {}.log 2>&1; echo \"{} \$(grep -a 'DONE (' {}.log | tail -1)\"" | tee ../results.txt
P
sha256sum fv2_cpu_tap_flat.v > flat.sha256; ls checks/*.sby | wc -l > count.txt
dk bash pool.sh "$jobs" "$limit" ${only:+"$only"}
exit; }
