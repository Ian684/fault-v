"""Attach minimum-width metal across reported same-net vertical gaps."""
import sys,re
from pathlib import Path
base,out=map(Path,sys.argv[1:3])
out.mkdir()
target={}
for entry in (base/'check.drc').read_text().split('violation type:')[1:]:
    layer=entry.split()[-1]
    if layer not in ('met1','met2') or entry.count('net:')!=1 or 'inst:' in entry: continue
    name=entry.split('net:')[1].split()[0]
    target[name]=(layer,*[round(float(v)*1000) for v in re.findall(r'\d+\.\d+',entry)])
lines={n:[] for n in target}
n=None
for line in open(base/'edit.def'):
    if line.startswith('    - '): n=line.split()[1]
    if n not in target: continue
    lines[n].append(line)
    if line.rstrip().endswith(';'): n=None
with (out/'patch.def').open('w') as f:
    for n,v in lines.items():
        l,a,b,c,d=target[n]
        anchors=[]
        for i,line in enumerate(v):
            p=line.strip().removeprefix('+ ').split()
            if len(p)<7 or p[0] not in ('ROUTED','NEW'): continue
            if p[1]!=l and 'M'+l[-1] not in p[6]: continue
            x,y=map(int,p[3:5])
            anchors.append((abs(x-(a+c)//2)+abs(y-(b+d)//2),x,y))
        dist,x,y=min(anchors)
        assert dist<500,(n,dist)
        print(n,l,x,y,a,b,c,d)
        lo=min(y,b-70)
        hi=max(y,d+70)
        idx=next(i for i,line in enumerate(v) if 'ROUTED' in line)
        assert idx<len(v)-1
        v.insert(idx+1,f'      NEW {l} ( {x} {y} ) RECT ( {a-x} {lo-y} {c-x} {hi-y} )\n')
        f.writelines(v)
(out/'names').write_text('\n'.join(lines)+'\n')
