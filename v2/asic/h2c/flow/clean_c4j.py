"""Combine only net edits with no markers on either edited route after checking."""
from pathlib import Path
import sys,re
out=Path(sys.argv[1])
out.mkdir()
selected={}
for path in map(Path,sys.argv[2:]):
    bad=set(re.findall(r'net:(\S+)',(path/'check.drc').read_text()))
    n=None
    for line in open(path/'patch.def'):
        if line.startswith('    - '):
            n=line.split()[1]
            if n in bad or n in selected: n=None
            else:
                selected[n]=[]
                print(n,path)
        if n:
            selected[n].append(line)
            if line.rstrip().endswith(';'): n=None
(out/'names').write_text('\n'.join(selected)+'\n')
with (out/'patch.def').open('w') as f:
    for v in selected.values(): f.writelines(v)
