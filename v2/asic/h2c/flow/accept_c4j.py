"""Select changed nets explaining removals but no additions relative to a shared base."""
from pathlib import Path
from collections import Counter
import re,sys
out,base,*trials=map(Path,sys.argv[1:])
out.mkdir()
def report(path):
    return Counter((path/'check.drc').read_text().split('violation type:')[1:])
def nets(entries):
    return Counter(n for e in entries.elements() for n in re.findall(r'net:(\S+)',e))
orig=report(base)
selected={}
for trial in trials:
    diff=report(trial)
    bad=nets(diff-orig)
    good=nets(orig-diff)
    n=None
    for line in open(trial/'patch.def'):
        if line.startswith('    - '):
            n=line.split()[1]
            if n in bad or n not in good or n in selected: n=None
            else:
                selected[n]=[]
                print(n,trial,good[n])
        if n:
            selected[n].append(line)
            if line.rstrip().endswith(';'): n=None
(out/'names').write_text(''.join(n+'\n' for n in selected))
with (out/'patch.def').open('w') as f:
    for v in selected.values(): f.writelines(v)
