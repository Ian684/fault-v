"""Run the five frozen 1.0 benches from the current commit, including sparse checkouts."""
import hashlib
import io
import json
import subprocess
import zipfile
from run import receipt, sources, V2
from suites import viv

g3 = V2/'evidence/g3/regress_zmmul'
g4 = V2/'evidence/g4/regress_zmmul_p'
root = receipt("legacy", [d/f'stream_mode{n}.csv' for d in (g3,g4) for n in (0,1)])
work = root / "final/design/sim"
work.mkdir(parents=True)
logs = work.parent / "logs"
logs.mkdir()
tops = ['tb_mem_arbiter','tb_sram_banks','tb_asic_boot','tb_loader_priority','tb_asic_streams']
benches = ['final/design/verify/'+name+'.sv' for name in tops]
archive = subprocess.check_output(['git','archive','--format=zip','HEAD',*benches,
                                   'final/design/verify/stream_cases.vec','final/design/programs'])
with zipfile.ZipFile(io.BytesIO(archive)) as z:
    z.extractall(root)
meta = json.loads((root/'meta.json').read_text())
for f in (root/'final').rglob('*'):
    if f.is_file():
        meta['sha256'][str(f.relative_to(root))] = hashlib.sha256(f.read_bytes()).hexdigest()
(root/'meta.json').write_text(json.dumps(meta,indent=2))
viv(work,'xvlog','--sv',*sources('h2t')[:-1],*(root/b for b in benches))
for top in tops:
    viv(work,'xelab',top,'-s',top,'--debug','typical','--mt','off')
    log = logs/(top+'.log')
    viv(work,'xsim',top,'-runall','-log',log)
    body = log.read_text()
    assert 'Fatal:' not in body and 'ERROR:' not in body and 'ALL ' in body, top
    print(top,'PASS',flush=True)
for n in (0,1):
    csv = f'stream_mode{n}.csv'
    actual = (logs/csv).read_text()
    assert actual == (g4/csv).read_text(), csv
    # Earlier G3 used the unpipelined multiplier. Retain its comparison
    # and require every difference to agree exactly with the G4 transition.
    def changes(data):
        return [(i,a,b) for i,(a,b) in enumerate(zip((g3/csv).read_text().splitlines(),
                                                     data.splitlines(), strict=True)) if a!=b]
    delta = changes(actual)
    (logs/(csv+'.g3.json')).write_text(json.dumps(delta,indent=2))
    assert delta == changes((g4/csv).read_text())
    print(csv, 'equal G4, rows different from G3', len(delta))
