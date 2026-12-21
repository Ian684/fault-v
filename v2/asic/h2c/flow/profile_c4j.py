from collections import Counter
g=Counter()
for line in open('eco/guide41'):
    n,l,*r=line.split()
    x,y,X,Y=map(int,r)
    if l=='met2' and y<2394300 and Y>2394300:
        g['V',x]+=1
    for a in [1104000,1152300,1794000]:
        if x<=a and X>a+6900 and l in ['met1','met3','met5']:
            g[a,y,l]+=1
for a in [1104000,1152300,1794000]:
    print(a)
    for i in (range(259,266) if a==1794000 else range(324,349)):
        print(i*6.9,*[g[a,i*6900,l] for l in ['met1','met3','met5']])
print([(i*6.9,g['V',i*6900]) for i in range(150,164)])
