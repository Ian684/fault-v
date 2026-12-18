#!/bin/bash
{
set -euo pipefail
v2=$(cd "$(dirname "$0")/../../.." && pwd)
cd "$v2"
img=ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302
out=$v2/evidence/runs/h2t3_formal_$(date -u +%Y%m%dT%H%M%SZ)_$(cut -c1-6 /proc/sys/kernel/random/uuid)
mkdir -p "$out"
echo "$out"
exec > >(tee "$out/formal.log") 2>&1
cmd=(docker run --pull=never --network none --rm --memory=3000m --memory-swap=3000m --cpus=8
     --user "$(id -u):$(id -g)" -v "$v2:/v2:ro" -v "$out:/work" -w /work
     "$img" sby --sequential h2t3.sby plic io mut_tie mut_w1c)
python3 - "$out" "${cmd[@]}" <<'PY'
import hashlib, json, subprocess, sys
from pathlib import Path

out = Path(sys.argv[1])
# Windows worktrees may have a drive-letter gitdir that Linux git cannot resolve.
git = 'git.exe' if Path('../.git').is_file() and ':/' in Path('../.git').read_text() else 'git'
def query(*args):
    return subprocess.check_output([git, *args], text=True).strip('\r\n')

here = Path('verify/formal/h2t3')
inputs = [here / f for f in ('run_h2t3_formal.sh', 'h2t3.sby', 'plic_formal.sv', 'io_formal.sv')]
inputs += list(map(Path, ('rtl/h2t/h2t_plic.sv', 'rtl/h2t/fault_v_io.sv', 'rtl/v1_zmmul_p/uart_tx.sv')))
meta = dict(commit=query('rev-parse', 'HEAD'), dirty=query('status', '--porcelain').splitlines(),
            command=sys.argv[2:], sha256={})
for p in inputs:
    data = p.read_bytes()
    meta['sha256'][str(p)] = hashlib.sha256(data).hexdigest()
    (out / p.name).write_bytes(data)
(out / 'meta.json').write_text(json.dumps(meta, indent=2) + '\n')

# Single-site mutants in the receipt only. Fail closed if the RTL changes.
def mutate(src, dst, old, new):
    text = (out / src).read_text()
    if text.count(old) != 1:
        raise ValueError(f'expected one occurrence of {old} in {src}')
    (out / dst).write_text(text.replace(old, new))

mutate('h2t_plic.sv', 'mut_tie.sv', 'prio[i] > bp', 'prio[i] >= bp')
mutate('fault_v_io.sv', 'mut_w1c.sv', ' & req_wdata[1:0]', '')
PY
"${cmd[@]}"
for job in plic io mut_tie mut_w1c; do
    expected=PASS
    if [[ $job == mut_* ]]; then expected=FAIL; fi
    grep -E "^$expected( |$)" "$out/h2t3_$job/status"
done
exit 0
}
