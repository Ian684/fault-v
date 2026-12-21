"""Extend LI contact metal toward same-net pin edges, then recheck the whole layout."""
from pathlib import Path
import re,sys
base,out=map(Path,sys.argv[1:3])
out.mkdir()
target={}
for entry in (base/'check.drc').read_text().split('violation type:')[1:]:
    if 'on Layer li1' in entry and entry.count('net:')==1:
        target[entry.split('net:')[1].split()[0]]=[round(float(v)*1000) for v in re.findall(r'\d+\.\d+',entry)]
lines={n:[] for n in target}
n=None
for line in open(base/'edit.def'):
    if line.startswith('    - '): n=line.split()[1]
    if n not in target: continue
    if 'L1M1' in line:
        x,y=map(int,re.findall(r'\( (\d+) (\d+)',line)[0])
        a,b,c,d=target[n]
        if abs(a-x)<400 and abs(b-y)<400:
            length=int(sys.argv[3])
            if c<=x-85:
                lines[n].append(f'      NEW li1 ( {a+85} {y} ) ( {x} * )\n')
                lines[n].append(line)
                continue
            z=y+(length if b>y else -length)
            lines[n].append(f'      NEW li1 ( {x} {min(y,z)} ) ( * {max(y,z)} )\n')
    lines[n].append(line)
    if line.rstrip().endswith(';'): n=None
with (out/'patch.def').open('w') as f:
    for n in lines: f.writelines(lines[n])
(out/'names').write_text(''.join(n+'\n' for n in lines))
