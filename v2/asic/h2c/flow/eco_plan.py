"""Turn an early STA look (signoff/early) into eco_c4j.py edits. Run in the implementation directory.

eco_plan.py <early dir> <netlist> <ops.json> [hold margin ns] [behind|wire]
Slew: the driver of every violating net gets a buffer sized by the RC-max load. Hold: Wishbone inputs and failing register pairs
get dlygate4sd3_1 cells (0.50 ns at TT).
"""
import collections
import json
import math
import os
import re
import sys

early, nl, out = sys.argv[1:4]
margin = float(sys.argv[4]) if len(sys.argv) > 4 else 0.3
OUT = {"X", "Y", "Q", "Q_N", "HI", "LO", "COUT", "SUM", "COUT_N"}
HD = "sky130_fd_sc_hd__"
pin, drv, loads = {}, {}, collections.defaultdict(list)
for m in re.finditer(r"\n\s*(sky130_fd_sc_hd__\w+)\s+(\S+)\s*\((.*?)\);", open(nl).read(), re.S):
    i, r = m[2].lstrip("\\"), m[1][len(HD):]
    for k, v in re.findall(r"\.(\w+)\(\s*([^()]*?)\s*\)", m[3]):
        v = v.strip().lstrip("\\")
        pin[i, k] = v
        if k in OUT:
            drv[v] = (i, k, r)
        elif k[0] != "V":
            loads[v].append((i, k, r))
cap, names, mapping = {}, {}, False
for line in open(early+"/max.spef"):
    if line.startswith("*NAME_MAP"):
        mapping = True
    elif mapping and re.match(r"\*\d+ ", line):
        a, b = line.split()
        names[a] = b.replace("\\", "")
    elif line.startswith("*D_NET"):
        _, a, c = line.split()
        cap[names.get(a, a).replace("\\", "")] = float(c)
bad = collections.defaultdict(float)
for line in open(early+"/max.electrical.rpt"):
    p = line.split()
    if "VIOL" in line:
        i, k = p[0].replace("\\", "").rsplit("/", 1)
        n = pin.get((i, k))
        if n:
            bad[n] = max(bad[n], float(p[2])/float(p[1]))
SIZE = [(.10, "buf_2"), (.28, "buf_4"), (.42, "buf_6"), (.65, "buf_8"), (1.0, "buf_12"), (9, "buf_16")]
RANK = {f"{a}{n}": n for a in ("buf_", "clkbuf_") for n in (1, 2, 4, 6, 8, 12, 16)}
UP = {1: "buf_2", 2: "buf_4", 4: "buf_8", 6: "buf_8", 8: "buf_12"}
ops, left = [], []
for n, v in sorted(bad.items(), key=lambda x: -x[1]):
    if n not in drv:
        left.append((n, "no driver cell"))
        continue
    i, k, r = drv[n]
    c = cap.get(n, 0)+.002*len(loads[n])
    if "clknet" in n or i.startswith("clkbuf") or n in ("clk", "clk_regs"):
        if r == "clkbuf_8":
            ops.append(["swap", i, HD+"clkbuf_16"])
        else:
            left.append((n, i, r, "clock", round(c, 3), round(v, 2)))
        continue
    want = next(b for lim, b in SIZE if c <= lim)
    if r in RANK:
        if RANK[r] >= RANK[want]:
            want = UP.get(RANK[r])
        if not want:
            ops.append(["repeat", i, n, HD+"buf_12", "half"])
            continue
        ops.append(["swap", i, HD+want])
    else:
        ops.append(["insert", i, k, HD+want])
print("nets", len(bad), "edits", collections.Counter((o[0], o[-1][len(HD):]) for o in ops))
print("left", len(left), left[:60])
worst, ends = {}, {}
for line in open(early+"/hold_sum.rpt"):
    p = line.split()
    if len(p) < 4 or not re.fullmatch(r"-?\d+\.\d+", p[-1]):
        continue
    s = float(p[-1])
    if p[1] == "(input)":
        worst[p[0]] = min(s, worst.get(p[0], 9))
    elif s < .08:
        ends[p[2]] = p[0]
if os.path.exists(early+"/port_hold.rpt"):  # worst path of every Wishbone input, also those hidden behind a worse input
    for line in open(early+"/port_hold.rpt"):
        p = line.split()
        if len(p) > 3 and p[1] == "(input)" and re.fullmatch(r"-?\d+\.\d+", p[-1]) and float(p[-1]) < .15:
            worst[p[0]] = min(float(p[-1]), worst.get(p[0], 9))
hold = []
for q, s in worst.items():
    use = [x for x in loads[q] if "diode" not in x[2]]
    assert len(use) == 1, (q, use)
    if sys.argv[5:] == ["wire"]:  # both ends are full: put the delay cells into the wire behind the input buffer
        hold.append(["repeat", use[0][0], "", HD+"dlygate4sd3_1", "only", math.ceil((margin-s)/.5)])
        continue
    if len(sys.argv) > 5:  # the pad side is full: delay the pins behind the input buffer instead
        use = [x for x in loads[pin[use[0][0], "X"]] if "diode" not in x[2]]
    hold += [["delay", *u[:2], HD+"dlygate4sd3_1", math.ceil((margin-s)/.5)] for u in use]
for e, start in ends.items():
    hold.append(["insert", *start.rsplit("/", 1), HD+"dlygate4sd3_1"] if sys.argv[5:] == ["wire"] else ["delay", *e.rsplit("/", 1), HD+"dlygate4sd3_1", 1])
print("hold", len(hold), "cells", sum(x[-1] if type(x[-1]) is int else 1 for x in hold))
late = {x[1] for x in hold}  # an input buffer that gets delay cells keeps its name in this round
json.dump([o for o in ops if o[1] not in late]+hold, open(out, "w"))
