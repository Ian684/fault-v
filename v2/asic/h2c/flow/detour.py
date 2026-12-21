"""Try local met1/met2 detours between existing met1 vertices from r1/42."""
import re, glob, heapq, itertools, sys
from collections import defaultdict, Counter
from pathlib import Path
import numpy as np

out=Path(sys.argv[1])
out.mkdir()
rpt=Path(glob.glob('runs/h2_eco_r1/01*/*.drc-42.rpt')[0]).read_text()
marks=defaultdict(list)
for entry in rpt.split('violation type:')[1:]:
    xy=[round(float(v)*1000) for v in re.findall(r'\d+\.\d+',entry)]
    for n in re.findall(r'net:(\S+)',entry):
        marks[n].append(xy)
lines=defaultdict(list)
obs=[]
vias={}
for line in open('eco/def.log'):
    p=line.split()
    if len(p)==6 and p[1] in ['met1','met2']:
        vias[p[0],p[1]]=list(map(int,p[2:]))
for line in open('eco/local41'):
    p=line.split()
    if p[0]=='pg' and p[-1] in ('met1','met2'):
        obs.append(('PG',int(p[-1][-1])-1,*map(int,p[1:5])))
for x,y,X,Y in [(1110000,1830000,1793100,2246540),(1110000,2400000,1793100,2816540)]:
    for l in (0,1):
        obs.append(('SRAM',l,x,y,X,Y))
f=open('eco/r1_42.def')
for line in f:
    if line.startswith('NETS '): break
for line in f:
    if line.startswith('END NETS'): break
    if line.startswith('    - '): n=line.split()[1]
    if n in marks: lines[n].append(line)
    if 'NEW ' not in line and 'ROUTED ' not in line: continue
    p=line.strip().removeprefix('+ ').split()
    if len(p)<7 or p[1] not in ('li1','met1','met2'): continue
    if p[2]!='(': continue
    x,y=map(int,p[3:5])
    if p[6]=='(':
        X=x if p[7]=='*' else int(p[7])
        Y=y if p[8]=='*' else int(p[8])
        if p[1]=='li1': continue
        if min(x,X)>1860000 or max(x,X)<1000000 or min(y,Y)>2500000 or max(y,Y)<1750000: continue
        obs.append((n,int(p[1][-1])-1,min(x,X)-70,min(y,Y)-70,max(x,X)+70,max(y,Y)+70))
    elif 1000000<x<1860000 and 1750000<y<2500000:
        for l,layer in enumerate(('met1','met2')):
            if (p[6],layer) in vias:
                a,b,c,d=vias[p[6],layer]
                obs.append((n,l,x+a,y+b,x+c,y+d))
print('shapes',len(obs),flush=True)

def detour(n,start,end):
    xs=np.unique([*range(min(start[0],end[0])//460*460-18170,max(start[0],end[0])+18000,460),start[0],end[0]])
    ys=np.unique([*range(min(start[1],end[1])//340*340-17850,max(start[1],end[1])+18000,340),start[1],end[1]])
    mask=np.ones((3,len(xs),len(ys)),bool)
    x0,x1,y0,y1=xs[0]-500,xs[-1]+500,ys[0]-500,ys[-1]+500
    for net,l,x,y,X,Y in obs:
        if x>x1 or y>y1 or X<x0 or Y<y0 or net==n: continue
        for idx,m in [(l,210),(2,300)]:
            mask[idx,xs.searchsorted(x-m+1):xs.searchsorted(X+m),ys.searchsorted(y-m+1):ys.searchsorted(Y+m)]=False
    a=(0,int(xs.searchsorted(start[0])),int(ys.searchsorted(start[1])))
    b=(0,int(xs.searchsorted(end[0])),int(ys.searchsorted(end[1])))
    if not mask[a] or not mask[b]: return
    q=[(0,0,a)]
    prev={a:None}
    cost={a:0}
    while q:
        _,g,u=heapq.heappop(q)
        if g!=cost[u]: continue
        if u==b: break
        l,i,j=u
        for v in ((l,i+1,j),(l,i-1,j),(l,i,j+1),(l,i,j-1),(1-l,i,j)):
            L,I,J=v
            if not (0<=I<len(xs) and 0<=J<len(ys) and mask[v]): continue
            if L!=l and not mask[2,i,j]: continue
            h=g+(15 if L!=l else 1 if (I!=i)==(l==0) else 3)
            if h>=cost.get(v,1e10): continue
            prev[v]=u
            cost[v]=h
            heapq.heappush(q,(h+abs(I-b[1])+abs(J-b[2]),h,v))
    else: return
    path=[]
    while u is not None:
        l,i,j=u
        path.append((l,int(xs[i]),int(ys[j])))
        u=prev[u]
    path.reverse()
    result=[]
    shapes=[]
    for axis,group in itertools.groupby(zip(path,path[1:]),lambda ab:next(k for k in range(3) if ab[0][k]!=ab[1][k])):
        segs=list(group)
        l,x,y=segs[0][0]
        L,X,Y=segs[-1][1]
        if axis==0:
            result.append(f'      NEW met1 ( {x} {y} ) M1M2_PR\n')
            for k in (0,1): shapes.append((n,k,x-160,y-160,x+160,y+160))
        else:
            x,X=sorted([x,X])
            y,Y=sorted([y,Y])
            result.append(f'      NEW met{l+1} ( {x} {y} ) ( {X} {Y} )\n')
            shapes.append((n,l,x-70,y-70,X+70,Y+70))
    obs.extend(shapes)
    return result

changed=[]
for n in sorted(lines,key=lambda n:-len(marks[n])):
    seg={}
    deg=Counter()
    for i,line in enumerate(lines[n]):
        p=line.split()
        if len(p)<7 or p[0]!='NEW' or p[2]!='(': continue
        x,y=map(int,p[3:5])
        if p[6]!='(':
            deg[x,y]+=4
        elif p[1]=='met1' and len(p)==10:
            X=x if p[7]=='*' else int(p[7])
            Y=y if p[8]=='*' else int(p[8])
            seg[i]=((x,y),(X,Y))
            deg[x,y]+=1
            deg[X,Y]+=1
    candidates=[]
    for i,(a,b) in seg.items():
        for j in range(i,min(i+45,len(lines[n]))):
            if j not in seg: break
            if j>i:
                c,d=seg[j]
                if b not in (c,d) or deg[b]!=2: break
                b=d if c==b else c
            if abs(b[0]-a[0])+abs(b[1]-a[1])>55000: break
            if j==i: hits=set()
            (x,y),(X,Y)=seg[j]
            for m,(r,s,R,S) in enumerate(marks[n]):
                if min(x,X)-150<=R and max(x,X)+150>=r and min(y,Y)-150<=S and max(y,Y)+150>=s:
                    hits.add(m)
            if hits and a!=b: candidates.append((-len(hits),i-j,i,j,a,b))
    for _,_,i,j,a,b in sorted(candidates)[:80]:
        new=detour(n,a,b)
        if new:
            print(n,i,j,a,b,len(new),flush=True)
            lines[n][i:j+1]=new
            changed.append(n)
            break
with (out/'patch.def').open('w') as f:
    print('VERSION 5.8 ;\nDIVIDERCHAR "/" ;\nBUSBITCHARS "[]" ;\nDESIGN fault_v_h2c_top ;\nUNITS DISTANCE MICRONS 1000 ;',file=f)
    print('NETS',len(changed),';',file=f)
    for n in changed: f.writelines(lines[n])
    print('END NETS\nEND DESIGN',file=f)
(out/'names').write_text(''.join(n+'\n' for n in changed))

