"""Wait for a new completed iteration or job exit. Stop a stalled owned job by ID."""
import re
import subprocess
import sys
import time
from pathlib import Path

job, log, previous = sys.argv[1:]
assert re.fullmatch('[a-f0-9]{12,64}', job)
while True:
    name = subprocess.run(['docker', 'inspect', '-f', '{{.Name}}', job],
                          capture_output=True, text=True).stdout.strip()
    data = Path(log).read_text(errors='replace')
    counts = list(map(int, re.findall(r'DRT-0199.*?violations = (\d+)', data)))
    if not name:
        print('exited', counts, data[-400:])
        break
    assert name.startswith('/fv2h2c-')
    if counts:
        best = counts.index(min(counts))
        age = len(counts)-1-best
        if age >= 4 or (age >= 3 and min(counts[best+1:]) > counts[best]):
            print('plateau', counts)
            subprocess.run(['docker', 'stop', '-t', '5', job], check=True)
            break
    if len(counts) > int(previous):
        print(counts, data[-260:])
        break
    time.sleep(10)
