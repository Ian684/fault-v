"""Summarize DRT reports by lower-left marker corner in microns."""
from pathlib import Path
import re
import sys

def curve(folder):
    for path in sorted(Path(folder).glob('*.drc-*.rpt'),
                       key=lambda p:int(p.stem.split('-')[-1])):
        data = path.read_text()
        boxes = re.findall(r'bbox = \( *([\d.]+), *([\d.]+)', data)
        hot = sum(1050 <= float(x) <= 1150 and 2200 <= float(y) <= 2450
                  for x, y in boxes)
        yield int(path.stem.split('-')[-1]), data.count('violation type'), hot

if __name__ == '__main__':
    for folder in sys.argv[1:]:
        print(folder, list(curve(folder)))
