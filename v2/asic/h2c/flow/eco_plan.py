"""Turn STA violators into eco_c4j.py edits. Run in the implementation directory.

eco_plan.py <sta dir> <netlist> <ops.json> elec=<report>[,...] size=<tt|ss> [above=<ns>] [log=<eco.log.json of earlier rounds>] hold=<report>[,...] need=<ns> [ports=<ns>]
Slew and capacitance: a weak driver gets a buffer sized by its RC-max load for the slower of the two size tables, or its _4 variant.
A net that already has a strong driver (buf_6 up) or a resistive wire (over 2.5 kohm) gets a repeater in the middle instead.
Hold: endpoints below `need` and Wishbone inputs below `ports` (default: need) get dlygate4sd3_1 cells (about 0.50 ns TT, 0.33 ns FF,
0.85 ns SS each). Those of an input may go anywhere on its unbranched way into the logic, the first place with room.
SRAM address and mask pins (0.04 ns slew limit of the TT-only macro model) are left out and counted.
"""
import collections
import json
import math
import re
import sys

sta, nl, out = sys.argv[1:4]
opt = dict(a.split("=", 1) for a in sys.argv[4:])
need, above = float(opt.get("need", 0.05)), float(opt.get("above", 0))
ports = float(opt.get("ports", need))
OUT = {"X", "Y", "Q", "Q_N", "HI", "LO", "COUT", "SUM", "COUT_N"}
HD = "sky130_fd_sc_hd__"
DELAY = {"tt": .50, "ff": .33, "ss": .85, "ma": .50, "ho": .50, "po": .50}  # by report name prefix
pin, drv, loads, sram = {}, {}, collections.defaultdict(list), set()
for m in re.finditer(r"\n\s*(sky130_\w+)\s+(\S+)\s*\((.*?)\);", open(nl).read(), re.S):
    i, r = m[2].lstrip("\\"), m[1].removeprefix(HD)
    if "sram" in r:
        sram.add(i)
        for k, v in re.findall(r"\.(\w+)\(\s*([^()]*?)\s*\)", m[3]):
            bits = [b.strip().lstrip("\\") for b in v.strip("{} \n").split(",")]
            for b, n in enumerate(reversed(bits)):
                if k[0] != "v" and k[:4] != "dout":
                    pin[i, f"{k}[{b}]" if len(bits) > 1 else k] = n
        continue
    for k, v in re.findall(r"\.(\w+)\(\s*([^()]*?)\s*\)", m[3]):
        v = v.strip().lstrip("\\")
        pin[i, k] = v
        if k in OUT:
            drv[v] = (i, k, r)
        elif k[0] != "V":
            loads[v].append((i, k, r))
cap, ohm, names, part, net = {}, {}, {}, "", ""
for line in open(sta+"/max.spef"):
    if line.startswith("*D_NET"):
        _, a, c = line.split()
        net = names.get(a, a).replace("\\", "")
        cap[net], ohm[net], part = float(c), 0., "*D_NET"
    elif re.match(r"\*[A-Z]", line):
        part = line.split()[0] if line[1] not in "IP" else part
    elif part == "*NAME_MAP" and line[0] == "*":
        a, b = line.split()
        names[a] = b.replace("\\", "")
    elif part == "*RES" and line[0].isdigit():
        ohm[net] += float(line.split()[3])
bad, macro = collections.defaultdict(float), 0
for f in filter(None, opt.get("elec", "").split(",")):
    for line in open(f"{sta}/{f}"):
        p = line.split()
        if "VIOL" not in line:
            continue
        i, _, k = p[0].replace("\\", "").rpartition("/")
        if i in sram and float(p[1]) < 1:
            macro += 1
            continue
        n = pin.get((i, k)) if i else k  # a bare name is a port
        if n and float(p[2]) >= above:
            bad[n] = max(bad[n], float(p[2])/float(p[1]))
SIZES = {"tt": [(.10, "buf_2"), (.28, "buf_4"), (.42, "buf_6"), (.65, "buf_8"), (1.0, "buf_12"), (9, "buf_16")],
         "ss": [(.13, "buf_2"), (.25, "buf_4"), (.35, "buf_6"), (.48, "buf_8"), (.72, "buf_12"), (9, "buf_16")]}
size = SIZES[opt.get("size", "tt")]
RANK = {f"{a}{n}": n for a in ("buf_", "clkbuf_") for n in (1, 2, 4, 6, 8, 12, 16)}
UP = {1: "buf_2", 2: "buf_4", 4: "buf_8", 6: "buf_8", 8: "buf_12", 12: "buf_16"}
ops, left = [], []
tried = {(x[1], k) for f in filter(None, opt.get("log", "").split(",")) for x in json.load(open(f)) if x[-1] and x[0] != "delay" for k in OUT}
for n, v in sorted(bad.items(), key=lambda x: -x[1]):
    if n not in drv:
        left.append((n, "no driver cell"))
        continue
    i, k, r = drv[n]
    if (i, k) in tried:  # an earlier round found no site for the first choice: a stronger driver, or a buffer behind the gate
        ops.append(["swap", i, HD+("buf_16" if RANK[r] > 6 else "buf_12")] if r in RANK and RANK[r] > 2 else
                   ["repeat", i, n, HD+"buf_2", "half"] if r in RANK else ["insert", i, k, HD+("buf_4" if cap.get(n, 0) > .1 else "buf_2")])
        continue
    c = cap.get(n, 0)+.002*len(loads[n])
    if "clknet" in n or i.startswith("clkbuf") or n in ("clk", "clk_regs"):
        if r == "clkbuf_8":
            ops.append(["swap", i, HD+"clkbuf_16"])
        else:
            left.append((n, i, r, "clock", round(c, 3), round(v, 2)))
        continue
    want = next(b for lim, b in size if c <= lim)
    if r in RANK:
        stiff = RANK[r] >= 6 or ohm.get(n, 0) > 2500
        if RANK[r] >= RANK[want]:
            want = UP.get(RANK[r])
        if stiff or not want or c > .9:
            ops.append(["repeat", i, n, HD+"buf_12", "half"])
        else:
            ops.append(["swap", i, HD+want])
    elif r[-2:] == "_2" and r[:2] != "df" and v < 1.15:
        ops.append(["resize", i, HD+r[:-1]+"4"])
    else:
        ops.append(["insert", i, k, HD+want])
print("nets", len(bad), "SRAM pins left out", macro, "edits", collections.Counter((o[0], o[-1].removeprefix(HD)) for o in ops))
print("left", len(left), left[:60])
worst, ends = {}, {}
for f in filter(None, opt.get("hold", "").split(",")):
    d = DELAY[f[:2]]
    for line in open(f"{sta}/{f}"):
        p = line.split()
        if len(p) < 4 or not re.fullmatch(r"-?\d+\.\d+", p[-1]) or float(p[-1]) >= (ports if p[1] == "(input)" else need):
            continue
        cells = math.ceil(((ports if p[1] == "(input)" else need)-float(p[-1]))/d)
        if p[1] == "(input)":
            worst[p[0]] = max(cells, worst.get(p[0], 0))
        else:
            ends[p[2]] = max(cells, ends.get(p[2], 0))
hold = []
for q, count in worst.items():
    places, net = [], q
    while len(use := [x for x in loads[net] if "diode" not in x[2]]) == 1:
        i, k, r = use[0]
        if k != "A" or (i, "X") not in pin or len(places) > 7:  # the first gate or flop behind the input's buffers
            places.append(["delay", i, k, HD+"dlygate4sd3_1", count])
            break
        places.append(["repeat", i, "", HD+"dlygate4sd3_1", "only", count])
        net = pin[i, "X"]
    assert places, (q, loads[q])
    hold.append(["any", places[0][1], places, count])
for e, count in ends.items():
    hold.append(["delay", *e.rsplit("/", 1), HD+"dlygate4sd3_1", count])
print("hold", len(hold), "inputs", len(worst), "endpoints", len(ends), "cells", sum(x[-1] for x in hold))
late = {y[1] for x in hold for y in (x[2] if x[0] == "any" else [x])}  # a cell that gets delay cells keeps its name in this round
json.dump([o for o in ops if o[1] not in late]+hold, open(out, "w"))
