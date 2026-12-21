from collections import Counter
import glob,re
for k in (41,26,29):
    data=[line.split() for line in open(f'eco/local{k}')]
    rpt=open(glob.glob(f'runs/h2_eco_r{1 if k==41 else 3}/01*/*.drc-{k}.rpt')[0]).read()
    markers=[tuple(map(float,re.findall(r'\d+\.\d+',l))) for l in rpt.splitlines() if 'bbox' in l]
    print(k,len(markers),Counter((int(x//20)*20,int(y//20)*20) for x,y,*_ in markers).most_common(8))
    for a,b,c,d in [(1050,2200,1150,2450),(1060,2320,1100,2360),(1780,1805,1818,1840)]:
        area=macro=0
        counts=Counter()
        grids=Counter()
        for t,*r in data:
            x,y=[int(i)/1000 for i in r[:2]]
            if t=='grid':
                if a<=x<c and b<=y<d and not (x>=1110 and (y<=2247 or y>=2400)):
                    l,cap,use=r[2:]
                    grids[l+'cap']+=float(cap)
                    grids[l+'use']+=float(use)
                    grids[l+'full']+=use==cap
                    grids[l]+=1
                continue
            X,Y=[int(i)/1000 for i in r[2:4]]
            s=max(0,min(X,c)-max(x,a))*max(0,min(Y,d)-max(y,b))
            if not s: continue
            if t=='cell':
                if X-x>500: macro+=s
                else:
                    area+=s
                    counts['cells']+=1
                    counts['diodes']+='diode' in r[4]
            elif t=='pin':
                counts['macroPin' if '.u_sram' in r[4] else 'pin']+=1
            else: counts[t+r[-1]]+=1
        print(a,round(area/((c-a)*(d-b)-macro),3),counts,grids)
    print(Counter(re.findall('net:([^ ]+)',rpt.replace('\n',' '))).most_common(5))
