#!/bin/bash
{
set -euo pipefail
v2=$(cd "$(dirname "$0")/../../.." && pwd)
cd "$v2"
img=ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302
out=$v2/evidence/runs/h2t4_formal_$(date -u +%Y%m%dT%H%M%SZ)_$(cut -c1-6 /proc/sys/kernel/random/uuid)
mkdir -p "$out"
echo "$out"
exec > >(tee "$out/formal.log") 2>&1
jobs=("$@")
if (( !$# )); then jobs=(cert_latency s5cert s4 s1 mut_busy mut_mask s2 s3 s5); fi
# Always discharge the companion lemma for an isolated S5cert rerun.
if [[ " ${jobs[*]} " == *" s5cert "* && " ${jobs[*]} " != *" cert_latency "* ]]; then
    jobs=(cert_latency "${jobs[@]}")
fi
cmd=(docker run --pull=never --network none --rm --memory=5600m --memory-swap=5600m --cpus=8
     --user "$(id -u):$(id -g)" -v "$v2:/v2:ro" -v "$out:/work" -w /work
     "$img" sby --sequential h2t4.sby "${jobs[@]}")
python3 - "$out" "${cmd[@]}" <<'PY'
import hashlib, json, subprocess, sys
from pathlib import Path

out = Path(sys.argv[1])
# Windows worktrees may have a drive-letter gitdir that Linux git cannot resolve.
git = 'git.exe' if Path('../.git').is_file() and ':/' in Path('../.git').read_text() else 'git'
def query(*args):
    return subprocess.check_output([git, *args], text=True).strip('\r\n')

here = Path('verify/formal/h2t4')
inputs = [here / f for f in ('run_h2t4_formal.sh', 'h2t4.sby', 'seq_formal.sv', 'cert_cut.sv', 'cert_formal.sv')]
inputs += list(map(Path, ('rtl/h2t/fv2_seq.sv', 'rtl/state/fv2_ring_chk.sv',
                         'rtl/feed/fv2_dot_engine2.sv', 'rtl/bounds/fv2_cert_unit.sv')))
base = '2c88c9e46b2433e69a603b25a8afe492460cbdfc'
old = subprocess.check_output([git,'show',base+':v2/rtl/h2t/fv2_seq.sv'])
assert old.count(b'module fv2_seq #') == 1
(out/'old.sv').write_bytes(old.replace(b'module fv2_seq #', b'module old_seq #'))
meta = dict(baseline=base, baseline_sha256=hashlib.sha256(old).hexdigest(), commit=query('rev-parse', 'HEAD'), dirty=query('status', '--porcelain').splitlines(),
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

mutate('fv2_seq.sv', 'mut_busy.sv', 'if (cfg_we && st == S_IDLE)', 'if (cfg_we && st != S_ERR)')
mutate('fv2_seq.sv', 'mut_mask.sv', 'selected[fr] && fw', 'fw')
PY
"${cmd[@]}"
for job in "${jobs[@]}"; do
    expected=PASS
    if [[ $job == mut_* ]]; then expected=FAIL; fi
    grep -E "^$expected( |$)" "$out/h2t4_$job/status"
done
exit 0
}
