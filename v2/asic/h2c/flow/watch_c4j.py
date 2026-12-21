"""Wait for a new best, plateau, bounce, timeout or exit. Never signal Docker."""
from pathlib import Path
import re
import sys
import time
from datetime import datetime, timezone

run, threshold, seconds = sys.argv[1:]
folder = Path("runs/h2c_" + run)
log = Path("eco/" + run + ".log")
deadline = time.monotonic() + int(seconds)
while True:
    counts = [int(n) for n in re.findall(r"DRT-0199.*violations = (\d+)", log.read_text())]
    done = Path("eco/" + run + ".exit").exists()
    if counts:
        best = min(counts)
        stale = len(counts) - 1 - counts.index(best)
        if best < int(threshold) or stale >= 4 or (stale >= 3 and min(counts[-3:]) > best):
            break
    if done or time.monotonic() >= deadline:
        break
    time.sleep(15)
print(datetime.now(timezone.utc), "exit", done, "native", counts)
for i in range(max(1,len(counts)-5),len(counts)):
    p = folder / f"continue.drc-{i}.rpt"
    if not p.exists():
        continue
    xy = [(float(x),float(y)) for x,y in re.findall(r"bbox = \( *([\d.]+), *([\d.]+)",p.read_text())]
    print(i,len(xy),sum(1050<=x<=1150 and 2200<=y<=2450 for x,y in xy),
          sum(1780<=x<=1818 and 1805<=y<=1840 for x,y in xy))
print(*log.read_text().splitlines()[-3:],sep="\n")
