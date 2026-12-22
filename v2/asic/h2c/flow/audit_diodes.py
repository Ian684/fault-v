"""Compare routed Tcl inventories after accounting for listed antenna additions."""
from pathlib import Path
import re
import sys

base, result, *lists = map(Path, sys.argv[1:])
added = {}
for path in lists:
    for line in path.read_text().splitlines():
        name, master, loc, *connections = line.split("\t")
        assert master == "sky130_fd_sc_hd__diode_2" and name not in added
        pins = dict(c.split("=",1) for c in connections)
        assert set(pins) == {"DIODE","VGND","VNB","VPB","VPWR"}
        assert pins["VGND"] == pins["VNB"] == "VGND"
        assert pins["VPB"] == pins["VPWR"] == "VPWR"
        added[name] = (master,pins)
instances = set()
seen = set()
def remove_pin(m):
    name,pin = m.groups()
    if name not in added:
        return m[0]
    assert added[name][1][pin] == net, (name,pin,net)
    assert (name,pin) not in seen
    seen.add((name,pin))
    return ""

before = base.read_text().splitlines()
after = []
for line in result.read_text().splitlines():
    name,rest = line.split(" ",1)
    if name in added:
        assert rest.split()[0] == added[name][0] and name not in instances
        instances.add(name)
        continue
    if "{ANTENNA_" in line:
        net = name.strip("{}")
        line = re.sub(r"\{(ANTENNA_\d+) (\w+)\} ?", remove_pin, line)
        line = line.replace("} } ", "}} ")
    after.append(line)
assert instances == set(added) and len(seen) == 5*len(added)
assert len(before) == len(after)
moves = []
for a,b in zip(before,after):
    if a == b:
        continue
    if re.fullmatch(r"\S+ \S+ \{-?\d+ -?\d+\} \S+",a) and a.split()[:2] == b.split()[:2]:
        moves.append((a,b))
    else:
        raise ValueError((a[:240],b[:240]))
print("Matched original inventory, added diodes",len(added),"placement changes",len(moves))
for a,b in moves:
    print(a,"=>",b)
