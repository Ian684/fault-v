"""Every firmware build used in this repository, before and after the change of fv2_main.c: which binaries differ?
   python fwcmp.py <old commit> <out dir>   (compiles the models here, builds in WSL with fwcmp.sh)"""
import json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
old, out = sys.argv[1], os.path.abspath(sys.argv[2]); REPO = os.getcwd(); V2 = os.path.join(REPO, 'v2'); sys.path.insert(0, os.path.join(V2, 'benchmarks'))
g10, g10b = (json.load(open(f'{V2}/benchmarks/{d}/registry.json', encoding='utf-8')) for d in ('g10', 'g10b'))
cells = [(w['model'], g10['models'][w['model']], h) for w in g10['workloads'] for h in w['hops']]
cells += [(n, p, h) for n, p in g10b['models'].items() for h in g10b['hops']]
cells += [('kws10_v1_flat', 'models/speech_pilot/kws10_v1/model_flat_s1.json', 256), ('kws10_v1_gap', 'models/speech_pilot/kws10_v1/model_gap_s1.json', 256)]
def comp(c):
    n, p, h = c; rows = []; res = {}
    for tag, tool, extra in (('', 'tools/fv2c.py', []), ('_cert', 'benchmarks/g10/fv2c_cert1.py', ['--cert=1']), ('_b7', 'tools/fv2c_b7.py', [])):
        d = f'{out}/{n}_{h}{tag}'
        r = subprocess.run([sys.executable, '-B', f'{V2}/{tool}', f'{V2}/{p}', d, f'--hop={h}', *extra], capture_output=True, text=True); res[tag] = (r.returncode, (r.stdout+r.stderr).strip()[-90:])
        if r.returncode: continue
        m = json.load(open(d+'/manifest.json')); gap = m['gap']; nch = m['T']+3 if n else 0
        fl = ['', '-DBUSY_TOUCH', '-DSTAMP', '-DSTAMP -DEPOCH_AT=5', f'-DSTAMP -DB6_DENSE -DB6_NCH={nch}'] + (['-DFAST_GAP', '-DSTAMP -DFAST_GAP', '-DSTAMP -DFAST_GAP -DEPOCH_AT=5'] if gap else [])
        if tag == '_b7': fl = ['-DSTAMP -DB7_SWSTATE']
        if tag == '_cert': fl = [] if gap else ['-DSTAMP -DCERT_HEAD', f'-DSTAMP -DCERT_HEAD -DB6_DENSE -DB6_NCH={nch}']
        rows += [(f'{n}_{h}{tag}', f) for f in fl]
    return rows, (n, h, res)
rows = []
with ThreadPoolExecutor(10) as e:
    for r, note in e.map(comp, cells):
        rows += r
        if note[2][''][0]: print('not compiled', *note)
open(out+'/builds.tsv', 'w', newline='\n').write(''.join(f'{i}\t{d}\t{f}\n' for i, (d, f) in enumerate(rows)))
os.makedirs(out+'/old', exist_ok=True); os.makedirs(out+'/new', exist_ok=True)
for f in ('build.sh', 'crt0.S', 'link.ld', 'fv2_main.c', 'fv2_b7.c'):
    open(f'{out}/old/{f}', 'wb').write(subprocess.run(['git', 'show', f'{old}:v2/runtime/fw2/{f}'], capture_output=True, check=True).stdout); open(f'{out}/new/{f}', 'wb').write(open(f'{V2}/runtime/fw2/{f}', 'rb').read())
print(len(cells), 'cells', len(rows), 'builds')
