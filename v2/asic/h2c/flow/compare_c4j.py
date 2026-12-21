import re,sys
from collections import Counter
from pathlib import Path
prev=None
for path in sys.argv[1:]:
    items=Counter(Path(path).read_text().split('violation type:')[1:])
    coords=re.findall(r'bbox = \( *([\d.]+), *([\d.]+)',Path(path).read_text())
    hot=sum(1050<=float(x)<=1150 and 2200<=float(y)<=2450 for x,y in coords)
    print(path,len(coords),hot)
    if prev is not None:
        print('added',sum((items-prev).values()),'removed',sum((prev-items).values()))
        print(''.join((items-prev).keys())[:500])
    prev=items
