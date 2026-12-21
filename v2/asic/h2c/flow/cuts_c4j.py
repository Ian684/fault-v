"""Count horizontal/vertical segments crossing the same cuts for old and trial guides."""
import sys
from collections import Counter
for path in sys.argv[1:]:
    counts=Counter()
    with open(path) as f:
        for line in f:
            p=line.split()
            if len(p)==6: _,l,x,y,X,Y=p
            elif len(p)==5: x,y,X,Y,l=p
            else: continue
            if l not in ('met1','met2'): continue
            x,y,X,Y=map(int,(x,y,X,Y))
            if l=='met1':
                for cut in [1110900,1800900]:
                    if x<cut<X: counts[cut,y]+=1
            elif y<2394300<Y: counts[2394300,x]+=1
    print(path)
    for cut,start,end in [(1110900,345,348),(1110900,325,328),(1800900,262,266),(2394300,152,161)]:
        print(cut,start,[counts[cut,i*6900] for i in range(start,end)])
