"""Group overlapping marker nets and identify the routes covering most markers."""
from pathlib import Path
from collections import Counter
import re,sys
data=Path(sys.argv[1]).read_text()
edges=[]
groups=[]
for e in data.split('violation type:')[1:]:
    if 'on Layer li1' in e: continue
    nets=set(re.findall(r'net:(\S+)',e))
    if not nets: continue
    edges.append(nets)
    union=nets.copy()
    for g in groups[:]:
        if nets & g:
            union.update(g)
            groups.remove(g)
    groups.append(union)
print('components',len(groups))
for g in sorted(groups,key=len,reverse=True)[:8]:
    sub=[e for e in edges if e&g]
    print(len(g),len(sub),Counter(n for e in sub for n in e).most_common(3))
while edges:
    n,hits=Counter(n for e in edges for n in sorted(e)).most_common(1)[0]
    edges=[e for e in edges if n not in e]
    print(n,hits,len(edges))
