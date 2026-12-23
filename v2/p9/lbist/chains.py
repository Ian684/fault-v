"""Network for test mode from a netlist: python3 chains.py <netlist> <liberty> <out prefix> [h2=<s1 netlist>]
Runs net.py (SRAM outputs unknown), then: test_mode = 1, scan enable = 0, all other ports unknown, outputs not observed. So everything
counted as detected goes through a scan cell. Writes <prefix>.net, <prefix>.map (chain and position of every input and observed net),
<prefix>.json (names), <prefix>.cand (nodes where a test point may go: cell outputs of the original netlist).
Without scan chains in the netlist the map has one chain with the flops in netlist order (only for the choice of test points).
"""
import json
import pathlib
import re
import subprocess
import sys

nl, lib, out = sys.argv[1:4]
h2 = dict(a.split("=", 1) for a in sys.argv[4:]).get("h2")
here = pathlib.Path(__file__).resolve().parent
subprocess.run([sys.executable, "-B", str(here / "../../asic/h2d/atpg/net.py"), nl, lib, out + ".net", out + ".json", "ram=x"], check=True, stdout=subprocess.DEVNULL)
info = json.load(open(out + ".json"))
text = open(nl).read()
ports = {}
for d, r, n in re.findall(r"^\s*(input|output)\s+(?:wire\s+)?(\[\d+:\d+\])?\s*(\S+?)\s*;", text, re.M):
    a, b = map(int, r[1:-1].split(":")) if r else (0, 0)
    for k in range(min(a, b), max(a, b) + 1):
        ports[f"{n}[{k}]" if r else n] = d
strip = lambda x: x.strip().lstrip("\\")
alias = {strip(a): strip(b) for a, b in re.findall(r"^\s*assign\s+(\S+)\s*=\s*(\S+)\s*;", text, re.M)}
flops, by_scd = {}, {}
for master, inst, body in re.findall(r"^\s*(sky130_fd_sc_hd__s?df\w+)\s+(\S+)\s*\((.*?)\);", text, re.M | re.S):
    pins = {k: strip(v) for k, v in re.findall(r"\.(\w+)\(\s*([^()]*?)\s*\)", body)}
    flops[strip(inst)] = pins
    if "SCD" in pins:
        by_scd.setdefault(pins["SCD"], []).append(strip(inst))
buf = {}
for master, inst, body in re.findall(r"^\s*(sky130_fd_sc_hd__(?:clk)?buf_\d+)\s+(\S+)\s*\((.*?)\);", text, re.M | re.S):
    pins = {k: strip(v) for k, v in re.findall(r"\.(\w+)\(\s*([^()]*?)\s*\)", body)}
    buf[pins["X"]] = pins["A"]


def root(n):
    while n in alias or n in buf:
        n = alias.get(n) or buf[n]
    return n


place, lengths = {}, []
scan_ins = sorted((p for p in ports if re.fullmatch(r"scan_in_\d+", p)), key=lambda p: int(p.rsplit("_", 1)[1]))
if scan_ins:
    for c, p in enumerate(scan_ins):
        n, k = p, 0
        while n in by_scd:
            i, = by_scd[n]
            place[i] = (c, k)
            n, k = flops[i]["Q"], k + 1
        assert root(f"scan_out_{p.rsplit('_', 1)[1]}") == n, (p, n)
        lengths.append(k)
else:
    place = {i: (0, k) for k, i in enumerate(flops)}
    lengths = [len(flops)]
assert len(place) == len(flops) == sum(lengths), (len(place), len(flops))
lines = open(out + ".net").read().split("\n")
nn, ns, no = map(int, lines[0].split())
nodes, site, observed = lines[1:1 + nn], lines[1 + nn].split(), lines[2 + nn].split()
name = dict(zip(map(int, site), info["names"]))
const = {"test_mode": 3, "reset_n": 3}  # node type 3 is the constant 1, 2 the constant 0, 1 unknown
free_ports = [p for p, d in ports.items() if d == "input"]
at, cells_in = 0, []
free = [i for i, l in enumerate(nodes) if l.startswith("0 ")]
assert len(free) == len(free_ports) + len(flops), (len(free), len(free_ports), len(flops))
for i, p in zip(free, free_ports):
    nodes[i] = f"{const.get(p, 2 if p.startswith('scan_enable') else 1)} 0 0"
for i in free[len(free_ports):]:
    inst, pin = name[i].rsplit("/", 1)
    assert pin == "Q"
    cells_in.append(place[inst])
keep, cells_out = [], []
for o in map(int, observed):
    inst, _, pin = name.get(o, "/").rpartition("/")
    if pin == "D" and inst in place:
        keep.append(o)
        cells_out.append(place[inst])
assert len(keep) == len(flops) == len(set(cells_out))
with open(out + ".net", "w") as f:
    f.write(f"{nn} {ns} {len(keep)}\n" + "\n".join(nodes) + "\n" + " ".join(site) + "\n" + " ".join(map(str, keep)) + "\n")
with open(out + ".map", "w") as f:
    f.write(f"{len(lengths)}\n" + " ".join(map(str, lengths)) + "\n" + "".join("%d %d\n" % c for c in cells_in + cells_out))
if h2:
    old = {strip(i) for i in re.findall(r"^\s*sky130_fd_sc_hd__\w+ (\S+) +\(", open(h2).read(), re.M)}
    info["original"] = [n.rsplit("/", 1)[0] in old for n in info["names"]]
    open(out + ".orig", "w").write("".join(f"{int(o)}\n" for o in info["original"]))
    with open(out + ".cand", "w") as f:
        f.writelines(f"{s}\n" for s, n, o in zip(site, info["names"], info["original"]) if o and n.rsplit("/", 1)[1] in ("X", "Y", "Q", "COUT", "SUM"))
info.update(chains=lengths, ports=ports, place={i: list(c) for i, c in place.items()})
json.dump(info, open(out + ".json", "w"))
print(json.dumps(dict(chains=len(lengths), longest=max(lengths), shortest=min(lengths), flops=len(flops), faults=2 * ns, original_faults=2 * sum(info.get("original", [])))))
