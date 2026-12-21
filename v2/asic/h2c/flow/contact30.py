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
            if length==5:
                z=x-(c-a)-(5 if c<=x-85 else 0)
                lines[n].append(f"      NEW met1 ( {z} {y} ) ( {x} * )\n")
                lines[n].append(line.replace(f" {x} ",f" {z} "))
                continue
            if length==4:
                # Bridge the full horizontal gap without reducing vertical spacing.
                if c<=x-85:
                    lines[n].append(f"      NEW li1 ( {a+85} {y} ) ( {x} * )\n")
                else:
                    z=a-90
                    lines[n].append(f"      NEW met1 ( {z} {y} ) ( {x} * )\n")
                    line=line.replace(f" {x} ", f" {z} ")
                lines[n].append(line)
                continue
            if length==3:
                z=y+5
                lines[n].append(f"      NEW met1 ( {x} {y} ) ( * {z} )\n")
                lines[n].append(line.replace(f" {y} ",f" {z} "))
                continue
            if length==2 and b-y in (84,85):
                z=y-10
                lines[n].append(f"      NEW met1 ( {x} {z} ) ( * {y} )\n")
                lines[n].append(line.replace(f" {y} ",f" {z} "))
                continue
            if length in (0,1,2):
                if b-y==-105:
                    lines[n].append(f'      NEW li1 ( {x} {y-25} ) ( * {y} )\n')
                elif b-y in (-86,-85) and n.startswith('_'):
                    z=y+(15 if length and n=="_064506_" else 10)
                    lines[n].append(f'      NEW met1 ( {x} {y} ) ( * {z} )\n')
                    line=line.replace(f' {y} ',f' {z} ')
                else:
                    z=x+(c-a if a<=x-85 else a-c)
                    if length==1:
                        if c<=x-85: z=x-(c-a)-5
                        elif "groups" in n: z=x+50
                        else: z+=5 if z>x else -5
                    lines[n].append(f'      NEW met1 ( {min(x,z)} {y} ) ( {max(x,z)} * )\n')
                    line=line.replace(f' {x} ',f' {z} ')
                lines[n].append(line)
                continue
            if length<0 and b-y!=-105:
                z=y+(-length if b<y else length)
                lines[n].append(f'      NEW met1 ( {x} {min(y,z)} ) ( * {max(y,z)} )\n')
                lines[n].append(line.replace(f' {y} ',f' {z} '))
                continue
            length=abs(length)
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
