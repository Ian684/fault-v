"""G9 E41: identity manifest of one H2 implementation (tool image, PDK, macros, SDC, netlist, configs, routed odb).

Usage (WSL host): python3 identity_manifest.py <impl> <out.json> <routed ODB> [extra files...]
Verifies inputs/identity.sha256 relative to the implementation directory and records the verified digests.
"""
import argparse, hashlib, json, os, re
from pathlib import Path

PPA = os.environ.get('FV2_PPA') or 'h2'
TOP = os.environ.get('FV2_TOP') or 'fault_v_asic_top'

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('impl')
parser.add_argument('out', type=Path)
parser.add_argument('routed_odb')
parser.add_argument('extra', nargs='*')
args = parser.parse_args()
R = Path(os.environ.get('FV2_ASIC_ROOT') or Path.home() / 'fv2_asic').absolute()
impl = args.impl
I = R / 'ppa' / PPA / impl
IMAGE = 'ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def host(p):
    return R / Path(p).relative_to('/work') if str(p).startswith('/work/') else Path(p)


def file_key(p):
    return f'/work/{p.relative_to(R).as_posix()}' if p.is_relative_to(R) else str(p)


files = {}
cfg_path = I / 'config_route.json'
cfg_data = cfg_path.read_bytes()
cfg = json.loads(cfg_data)
if os.environ.get("FV2_TOP") and cfg["DESIGN_NAME"] != TOP:
    raise SystemExit(f"Expected DESIGN_NAME={TOP}")
files[file_key(cfg_path)] = hashlib.sha256(cfg_data).hexdigest()
state_path = I / 'state_route.json'
files[file_key(state_path)] = sha(state_path)
identity_path = I / 'inputs/identity.sha256'
identity_data = identity_path.read_bytes()
files[file_key(identity_path)] = hashlib.sha256(identity_data).hexdigest()
entries = identity_data.decode('utf-8').splitlines()
if not entries:
    raise SystemExit(f'{identity_path}: no checksum entries')

inherited = 0
base = I
variant = I / 'inputs/variant.txt'
entry_pattern = r'([0-9a-fA-F]{64}) [ *](.+)'
# Variant launchers copied the base list verbatim and appended local entries (two for config_route/state_route; k5r
# also re-recorded its own config_floorplan.json with the keep-outs). The copied prefix is verified in the base
# implementation, the appended entries here, so both floorplans are checked and recorded.
if variant.is_file() and len(entries) > 2:
    origin = re.match(r'base=([a-zA-Z0-9_-]+) overrides=', variant.read_text())
    if origin:
        candidate = I.parent / origin[1]
        original = candidate / 'inputs/identity.sha256'
        prefix = original.read_text().splitlines() if original.is_file() else []
        local = [re.fullmatch(entry_pattern, line) for line in entries[len(prefix):]]
        if prefix and entries[:len(prefix)] == prefix and local and all(local) \
                and {m[2] for m in local} >= {'config_route.json', 'state_route.json'}:
            inherited, base = len(prefix), candidate

resolved = []
for index, line in enumerate(entries):
    match = re.fullmatch(entry_pattern, line)
    if not match:
        raise SystemExit(f'{identity_path}: malformed checksum entry: {line!r}')
    expected, name = match.groups()
    path = host(name)
    if not path.is_absolute():
        path = (base if index < inherited else I) / path
    resolved.append((index, expected, name, path))
# A later entry for the same file supersedes an earlier one (k5 re-recorded config_floorplan.json after its keep-outs
# were added; line 1 still holds the earlier floorplan). Only the last entry is verified; superseded ones are recorded.
last = {file_key(path): index for index, _, _, path in resolved}
superseded = []
for index, expected, name, path in resolved:
    key = file_key(path)
    if last[key] != index:
        superseded.append({'line': index + 1, 'file': key, 'sha256': expected.lower()})
        continue
    actual = files[key] if key in files else sha(path)
    if actual != expected.lower():
        raise SystemExit(f'{identity_path}: SHA-256 mismatch for {name}: expected {expected}, got {actual}')
    files[key] = actual

for p in re.findall(r'"(/work/[^"]+)"', json.dumps(cfg)):
    q = host(p)
    if p not in files and q.is_file():
        files[p] = sha(q)
for p in (args.routed_odb, *args.extra):
    files[p] = sha(host(p))
nl = (I / 'inputs/netlist_path').read_text().strip()
if nl not in files:
    files[nl] = sha(host(nl))
for p in (I / 'inputs').glob('*'):
    key = file_key(p)
    if key not in files and p.is_file():
        files[key] = sha(p)
pdk = re.search(r'versions/([0-9a-f]{40})', json.dumps(cfg))
rec = {'impl': impl, 'image': IMAGE, 'pdk': 'sky130A', 'pdk_version': pdk[1] if pdk else None,
       'clock_period_ns': cfg.get('CLOCK_PERIOD'), 'design': cfg.get('DESIGN_NAME'),
       'macros': {k: len(v.get('instances', {})) for k, v in cfg.get('MACROS', {}).items()},
       'identity_superseded_entries': superseded, 'files': dict(sorted(files.items()))}
args.out.write_text(json.dumps(rec, indent=1) + '\n')
print('IDENTITY', impl, len(files), 'files', 'clock', rec['clock_period_ns'], 'ns', 'macros', rec['macros'])
