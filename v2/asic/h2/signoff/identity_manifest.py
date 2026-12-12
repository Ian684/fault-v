"""G9 E41: identity manifest of one H2 implementation (tool image, PDK, macros, SDC, netlist, configs, routed odb).

Usage (WSL host): python3 identity_manifest.py <impl> <out.json> [extra files...]
Hashes every file the implementation's configs and identity.sha256 name, plus the extra files given.
"""
import hashlib, json, re, sys
from pathlib import Path

R = Path.home() / 'fv2_asic'
impl, out = sys.argv[1], Path(sys.argv[2])
I = R / 'ppa/h2' / impl
IMAGE = 'ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def host(p):
    return R / Path(p).relative_to('/work') if str(p).startswith('/work/') else Path(p)


files = {}
cfg = json.loads((I / 'config_route.json').read_text())
for p in re.findall(r'"(/work/[^"]+)"', json.dumps(cfg)):
    q = host(p)
    if q.is_file():
        files[p] = sha(q)
for p in sys.argv[3:]:
    files[p] = sha(host(p))
nl = (I / 'inputs/netlist_path').read_text().strip()
files[nl] = sha(host(nl))
for p in (I / 'inputs').glob('*'):
    if p.is_file():
        files[f'/work/{p.relative_to(R)}'] = sha(p)
pdk = re.search(r'versions/([0-9a-f]{40})', json.dumps(cfg))
rec = {'impl': impl, 'image': IMAGE, 'pdk': 'sky130A', 'pdk_version': pdk[1] if pdk else None,
       'clock_period_ns': cfg.get('CLOCK_PERIOD'), 'design': cfg.get('DESIGN_NAME'),
       'macros': {k: len(v.get('instances', {})) for k, v in cfg.get('MACROS', {}).items()},
       'files': dict(sorted(files.items()))}
out.write_text(json.dumps(rec, indent=1) + '\n')
print('IDENTITY', impl, len(files), 'files', 'clock', rec['clock_period_ns'], 'ns', 'macros', rec['macros'])
