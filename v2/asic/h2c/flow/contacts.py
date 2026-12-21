import re,sys
from pathlib import Path
base=Path(sys.argv[1])
target={}
for entry in (base/'check.drc').read_text().split('violation type:')[1:]:
    if 'on Layer li1' in entry:
        target[entry.split('net:')[1].split()[0]]=[round(float(v)*1000) for v in re.findall(r'\d+\.\d+',entry)]
n=None
for line in open(base/'edit.def'):
    if line.startswith('    - '): n=line.split()[1]
    if n not in target or 'L1M1' not in line: continue
    x,y=map(int,re.findall(r'\( (\d+) (\d+)',line)[0])
    a,b,c,d=target[n]
    if abs(a-x)<400 and abs(b-y)<400: print(n,x,y,a-x,b-y,c-x,d-y,line.split(')')[1].strip())
