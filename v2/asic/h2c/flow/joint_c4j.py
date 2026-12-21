"""Joint component routing. Use from implementation directory with compiled joint_search.so."""
import re, itertools, sys, ctypes
from collections import defaultdict, Counter
from pathlib import Path
import numpy as np

out=Path(sys.argv[1])

base=Path(sys.argv[2])
rpt=(base/'check.drc').read_text()
marks=defaultdict(list)
for entry in rpt.split('violation type:')[1:]:
    if 'on Layer li1' in entry: continue
    xy=[round(float(v)*1000) for v in re.findall(r'\d+\.\d+',entry)]
    for n in re.findall(r'net:(\S+)',entry):
        marks[n].append(xy)
components=[]
for n,boxes in marks.items():
    group={n}
    for c in components[:]:
        if any(set(map(tuple,marks[k])) & set(map(tuple,boxes)) for k in c):
            group.update(c)
            components.remove(c)
    components.append(group)
group=sorted(components,key=lambda c:-sum(len(marks[k]) for k in c))[int(sys.argv[3])]
print('component',len(group),sorted(group),flush=True)
search=ctypes.CDLL(str((out/'joint_search.so').resolve())).search
lines=defaultdict(list)
obs=[]
vias={}
for line in open('eco/def.log'):
    p=line.split()
    if len(p)==6 and p[1] in ['met1','met2','met3','met4']:
        vias[p[0],p[1]]=list(map(int,p[2:]))
for line in open('eco/local41'):
    p=line.split()
    if p[0]=='pin':
        obs.append(('PIN',0,*map(int,p[1:5])))
    if p[0]=='pg' and p[-1] in ('met1','met2','met3','met4'):
        obs.append(('PG',int(p[-1][-1])-1,*map(int,p[1:5])))
for x,y,X,Y in [(1110000,1830000,1793100,2246540),(1110000,2400000,1793100,2816540)]:
    for l in range(4):
        obs.append(('SRAM',l,x,y,X,Y))
f=open(base/'edit.def')
for line in f:
    if line.startswith('NETS '): break
for line in f:
    if line.startswith('END NETS'): break
    if line.startswith('    - '): n=line.split()[1]
    if n in group:
        p=line.strip().split()
        if len(p)==10 and p[0]=='NEW' and p[2]=='(' and p[6]=='(' and p[1].startswith('met'):
            x,y=map(int,p[3:5])
            X=x if p[7]=='*' else int(p[7])
            Y=y if p[8]=='*' else int(p[8])
            horizontal=x!=X
            a,b=(x,X) if horizontal else (y,Y)
            cuts={a,b}
            if b-a>9000:
                for r,s,R,S in marks[n]:
                    m=r if horizontal else s
                    if abs((s-y) if horizontal else (r-x))>40000: continue
                    for delta in (-22000,-9200,-2300,2300,9200,22000):
                        pitch=460 if horizontal else 340
                        z=(m+delta)//pitch*pitch+pitch//2
                        if a+1000<z<b-1000: cuts.add(z)
            for u,v in zip(sorted(cuts),sorted(cuts)[1:]):
                lines[n].append(f'      NEW {p[1]} ( {u if horizontal else x} {y if horizontal else u} ) ( {v if horizontal else X} {Y if horizontal else v} )\n')
        else: lines[n].append(line)
    if n in group: continue
    if 'NEW ' not in line and 'ROUTED ' not in line: continue
    p=line.strip().removeprefix('+ ').split()
    if len(p)<7 or p[1] not in ('li1','met1','met2','met3','met4'): continue
    if p[2]!='(': continue
    x,y=map(int,p[3:5])
    if p[6]=='(':
        X=x if p[7]=='*' else int(p[7])
        Y=y if p[8]=='*' else int(p[8])
        if p[1]=='li1': continue
        if min(x,X)>1860000 or max(x,X)<1000000 or min(y,Y)>2500000 or max(y,Y)<1750000: continue
        w=70 if p[1] in ('met1','met2') else 150
        obs.append((n,int(p[1][-1])-1,min(x,X)-w,min(y,Y)-w,max(x,X)+w,max(y,Y)+w))
    elif 1000000<x<1860000 and 1750000<y<2500000:
        for l,layer in enumerate(('met1','met2','met3','met4')):
            if (p[6],layer) in vias:
                a,b,c,d=vias[p[6],layer]
                obs.append((n,l,x+a,y+b,x+c,y+d))
print('shapes',len(obs),flush=True)


# Index rectangles in 10 um bins. The route graph uses vertices (layer,x,y).
bins=defaultdict(list)
def index(r):
    net,l,x,y,X,Y=r
    for i in range(x//10000,X//10000+1):
        for j in range(y//10000,Y//10000+1):
            bins[i,j].append(r)
for r in obs: index(r)
def detour(n,start,end,extra):
    sl,sx,sy=start
    el,ex,ey=end
    x0=min(sx,ex)-12000
    x1=max(sx,ex)+12000
    y0=min(sy,ey)-12000
    y1=max(sy,ey)+12000
    xs=np.unique([*range(x0//230*230,x1,230),sx,ex])
    ys=np.unique([*range(y0//170*170,y1,170),sy,ey])
    mask=np.ones((7,len(xs),len(ys)),np.uint8)
    rows=set()
    for i in range((x0-1200)//10000,(x1+1200)//10000+1):
        for j in range((y0-1200)//10000,(y1+1200)//10000+1):
            rows.update(bins[i,j])
    rows.update(extra)
    for net,l,x,y,X,Y in rows:
        if l>=4 or net==n or x>x1+500 or y>y1+500 or X<x0-1000 or Y<y0-1000: continue
        for idx,m in ([(0,210),(4,300)],[(1,210),(4,300),(5,325)],[(2,450),(5,465),(6,490)],[(3,450),(6,465)])[l]:
            mask[idx,xs.searchsorted(x-m+1):xs.searchsorted(X+m),ys.searchsorted(y-m+1):ys.searchsorted(Y+m)]=False
    a=(sl,int(xs.searchsorted(sx)),int(ys.searchsorted(sy)))
    b=(el,int(xs.searchsorted(ex)),int(ys.searchsorted(ey)))
    if not mask[a] or not mask[b]: return
    pathbuf=np.empty(mask.size,dtype=np.int32)
    length=search(len(xs),len(ys),int(np.ravel_multi_index(a,mask.shape)),
                  int(np.ravel_multi_index(b,mask.shape)),ctypes.c_void_p(mask.ctypes.data),
                  ctypes.c_void_p(pathbuf.ctypes.data))
    if not length: return
    path=[(int(l),int(xs[i]),int(ys[j])) for l,i,j in zip(*np.unravel_index(pathbuf[:length],mask.shape))]
    result=[]
    shapes=[]
    for axis,group in itertools.groupby(zip(path,path[1:]),lambda ab:next(k for k in range(3) if ab[0][k]!=ab[1][k])):
        segs=list(group)
        l,x,y=segs[0][0]
        L,X,Y=segs[-1][1]
        if axis==0:
            for k in range(min(l,L),max(l,L)):
                via=f'M{k+1}M{k+2}_PR'
                result.append(f'      NEW met{k+1} ( {x} {y} ) {via}\n')
                for z in (k,k+1):
                    r,s,R,S=vias[via,f'met{z+1}']
                    shapes.append((n,z,x+r,y+s,x+R,y+S))
        else:
            x,X=sorted([x,X])
            y,Y=sorted([y,Y])
            result.append(f'      NEW met{l+1} ( {x} {y} ) ( {X} {Y} )\n')
            w=70 if l<2 else 150
            shapes.append((n,l,x-w,y-w,X+w,Y+w))
    return result,shapes

def shapes_for(n,line):
    p=line.strip().removeprefix('+ ').split()
    if len(p)<7 or p[0] not in ('NEW','ROUTED'): return []
    x,y=map(int,p[3:5])
    if p[6]!='(':
        return [(n,int(layer[-1])-1,x+a,y+b,x+c,y+d)
                for (via,layer),(a,b,c,d) in vias.items() if via==p[6]]
    if p[1]=='li1': return []
    X=x if p[7]=='*' else int(p[7])
    Y=y if p[8]=='*' else int(p[8])
    l=int(p[1][-1])-1
    w=70 if l<2 else 150
    return [(n,l,min(x,X)-w,min(y,Y)-w,max(x,X)+w,max(y,Y)+w)]

tasks={}
old={}

for n in sorted(lines,key=lambda n:-len(marks[n])):
    old[n]=[shapes_for(n,line) for line in lines[n]]
    seg={}
    adj=defaultdict(list)
    fixed=set()
    seeds={}
    for i,line in enumerate(lines[n]):
        p=line.strip().removeprefix('+ ').split()
        if len(p)<7 or p[0] not in ('NEW','ROUTED') or p[2]!='(': continue
        x,y=map(int,p[3:5])
        l=0 if p[1]=='li1' else int(p[1][-1])-1
        a=l,x,y
        if p[1]=='li1':
            fixed.add(a)
            continue
        if p[6]!='(':
            b=l+1,x,y
        else:
            X=x if p[7]=='*' else int(p[7])
            Y=y if p[8]=='*' else int(p[8])
            b=l,X,Y
        if p[6]=="RECT" or l>=4 or b[0]>=4 or p[0]=='ROUTED' or p[-1]==';' or len(p) not in (7,10):
            fixed.update([a,b])
            continue
        seg[i]=(a,b)
        adj[a].append(i)
        adj[b].append(i)
        if l>3: continue
        _,X,Y=b
        for m,(r,s,R,S) in enumerate(marks[n]):
            if min(x,X)-160<=R and max(x,X)+160>=r and min(y,Y)-160<=S and max(y,Y)+160>=s:
                seeds.setdefault(i,set()).add(m)
    def leg(u,i):
        ans=[(u,())]
        while len(adj[u])==2 and u not in fixed and len(ans)<50:
            j=next((k for k in adj[u] if k!=i),None)
            if j is None or j in ans[-1][1]: break
            a,b=seg[j]
            u=b if a==u else a
            ans.append((u,ans[-1][1]+(j,)))
            i=j
        return ans
    candidates={}
    for i in seeds:
        for a,A in leg(seg[i][0],i):
            for b,B in leg(seg[i][1],i):
                if a==b or abs(b[1]-a[1])+abs(b[2]-a[2])>75000: continue
                remove=frozenset((*A,i,*B))
                hits=set().union(*(seeds.get(k,set()) for k in remove))
                candidates[remove]=(-len(hits),-len(remove),a,b)
    todo=sorted(candidates.items(),key=lambda item:item[1])
    for remove,(hits,_,a,b) in todo:
        if any(not (1005000<x<1855000 and 1760000<y<2490000) for l,x,y in (a,b)): continue
        if any(min(x,X)-320<=R and max(x,X)+320>=r and min(y,Y)-320<=S and max(y,Y)+320>=s
               for l,x,y in (a,b) for X,Y in [(x,y)] for r,s,R,S in marks[n]): continue
        tasks[n]=(remove,a,b)
        break
print('tasks',len(tasks),flush=True)
# Allocate tracks with all selected chains ripped up. Restore failed chains
# and reroute affected peers until every replacement avoids restored metal.
active=dict(tasks)
while active:
    extra=[r for n in old for i,sh in enumerate(old[n]) if n not in active or i not in active[n][0] for r in sh]
    failed=[]
    edits={}
    for n,(remove,a,b) in active.items():
        result=detour(n,a,b,extra)
        if result:
            edits[n],metal=result
            extra.extend(metal)
        else: failed.append(n)
    print('pass',len(active),'routed',len(edits),flush=True)
    if not failed: break
    for n in failed: del active[n]
changed=list(active)
for n,(remove,a,b) in active.items():
    print(n,len(remove),a,b,len(edits[n]))
    for k in remove: lines[n][k]=''
    lines[n][min(remove)]=''.join(edits[n])
with (out/'patch.def').open('w') as f:
    print('VERSION 5.8 ;\nDIVIDERCHAR "/" ;\nBUSBITCHARS "[]" ;\nDESIGN fault_v_h2c_top ;\nUNITS DISTANCE MICRONS 1000 ;',file=f)
    print('NETS',len(changed),';',file=f)
    for n in changed: f.writelines(lines[n])
    print('END NETS\nEND DESIGN',file=f)
(out/'names').write_text(''.join(n+'\n' for n in changed))


