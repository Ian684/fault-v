"""Local timing repair on a clean routed layout: every edit is one cell and a few short met1..met4 stubs.

eco_c4j.py <run dir: edit.def, after, ops.json> <standard-cell LEF>   writes edits.tsv, patch.def, eco.log.json

ops:
  ["swap", inst, new master]            replace a buffer; its input and output nets keep their names
  ["insert", inst, pin, buffer master]  driver pin -> new net -> buffer -> the old net
  ["delay", inst, pin, master, count]   old net -> count delay cells -> load pin
An edit that finds no legal site and stubs is undone completely and reported. Wires are only removed from the edited pin back
to the next junction, at most PRUNE nm. Same spacing model as hook_c4j.py; the real check is check_drc after import.
"""
import bisect
from collections import defaultdict
import heapq
import json
import re
import sys
import time
from pathlib import Path

run = Path(sys.argv[1])
SP, HW = (140, 140, 300, 300, 1600), (70, 70, 150, 150, 800)
VIAS = ("M1M2_PR", "M2M3_PR", "M3M4_PR")
SPAN = {"L1M1": (0,), "M1M2": (0, 1), "M2M3": (1, 2), "M3M4": (2, 3), "M4M5": (3, 4)}
CUT = {"L1M1": 360, "M1M2": 320, "M2M3": 400, "M3M4": 400}
AREA = (83000, 67600, 240000, 240000)
TILE, STEP, PRUNE = 10000, 85, 4000
via_box = defaultdict(dict)
for line in open("eco/def.log"):
    p = line.split()
    if len(p) == 6 and p[1].startswith("met"):
        via_box[p[0]][int(p[1][3])-1] = tuple(map(int, p[2:]))
PG_VIA = {0: (1440, 240), 1: (1410, 185), 2: (1500, 270), 3: (1500, 240)}


def pad(via, l):
    a, b, c, d = via_box[via][l]
    return max(-a, c), max(-b, d)


BOX = {"wire": {l: (HW[l], HW[l]) for l in range(4)}, "L1M1": {0: pad("L1M1_PR_MR", 0)},
       **{v[:4]: {k: pad(v, k), k+1: pad(v, k+1)} for k, v in enumerate(VIAS)}}

# ---- library
macros, name = {}, None
pin = layer = None
for line in open(sys.argv[2]):
    p = line.split()
    if not p:
        continue
    if p[0] == "MACRO":
        name, pin, layer = p[1], None, None
        macros[name] = dict(size=None, met=[], pins=defaultdict(list))
    elif name is None:
        continue
    elif p[0] == "SIZE":
        macros[name]["size"] = (round(float(p[1])*1000), round(float(p[3])*1000))
    elif p[0] == "PIN":
        pin = p[1]
    elif p[0] == "OBS":
        pin = None
    elif p[0] == "LAYER":
        layer = p[1]
    elif p[0] == "RECT" and layer:
        r = tuple(round(float(v)*1000) for v in p[1:5])
        if layer.startswith("met"):
            macros[name]["met"].append((int(layer[3])-1, *r))
        if pin and layer == "li1":
            macros[name]["pins"][pin].append(r)


def place_rect(inst, r):
    master, x, y, o = insts[inst]
    w, h = macros[master]["size"]
    a, b, c, d = r
    if o in ("MY", "R180"):
        a, c = w-c, w-a
    if o in ("MX", "R180"):
        b, d = h-d, h-b
    return x+a, y+b, x+c, y+d


def pin_rects(inst, pin):
    return [place_rect(inst, r) for r in macros[insts[inst][0]]["pins"][pin]]


# ---- state with undo: every change appends its inverse to the journal
bins, busy, insts = defaultdict(list), defaultdict(list), {}
elems = defaultdict(dict)      # net -> key -> ("seg", l, x, y, X, Y, raw, ext, ext) | ("rect", l, x, y, box, raw) | ("via", name, x, y, raw)
conn = defaultdict(dict)       # inst -> pin -> net
journal, serial = [], [0]


def shape_bins(s):
    return ((i, j) for i in range(s[2]//TILE, s[4]//TILE+1) for j in range(s[3]//TILE, s[5]//TILE+1))


def add_shape(s, log=True):
    for k in shape_bins(s):
        bins[k].append(s)
    if log:
        journal.append((del_shape, s))


def del_shape(s, log=True):
    for k in shape_bins(s):
        bins[k].remove(s)
    if log:
        journal.append((add_shape, s))


def metal(e):
    """Metal of one wire element: (layer, x0, y0, x1, y1)."""
    if e[0] == "seg":
        _, l, x, y, X, Y = e[:6]
        w = HW[l]
        return [(l, x-w, y-w, X+w, Y+w)]
    if e[0] == "rect":
        _, l, x, y, r = e[:5]
        return [(l, x+r[0], y+r[1], x+r[2], y+r[3])]
    _, v, x, y = e[:4]
    return [(l, x+b[0], y+b[1], x+b[2], y+b[3]) for l, b in via_box[v].items()]


def drop_elem(net, key, log=True):
    elems[net].pop(key)


def put_elem(net, key, e, log=True):
    elems[net][key] = e


def add_elem(net, e, log=True):
    serial[0] += 1
    key = serial[0]
    elems[net][key] = e
    for m in metal(e):
        add_shape((net, *m), log)
    if log:
        journal.append((drop_elem, net, key))


def del_elem(net, key):
    e = elems[net].pop(key)
    for m in metal(e):
        del_shape((net, *m))
    journal.append((put_elem, net, key, e))


def add_inst(inst, master, x, y, o, log=True):
    insts[inst] = (master, x, y, o)
    w = macros[master]["size"][0]
    busy[y].append((x, x+w))

    def back(log):
        busy[y].remove((x, x+w))
        insts.pop(inst)
    if log:
        journal.append((back,))
    for m in macros[master]["met"]:
        add_shape(("CELL", m[0], *place_rect(inst, m[1:])), log)


def del_inst(inst):
    master, x, y, o = insts[inst]
    w = macros[master]["size"][0]
    for m in macros[master]["met"]:
        del_shape(("CELL", m[0], *place_rect(inst, m[1:])))
    busy[y].remove((x, x+w))
    insts.pop(inst)

    def back(log):
        busy[y].append((x, x+w))
        insts[inst] = (master, x, y, o)
    journal.append((back,))


def undo(mark):
    while len(journal) > mark:
        f, *a = journal.pop()
        f(*a, log=False)


# ---- load
t0 = time.time()
for line in open(run / "after"):
    m = re.match(r"(.*) (\S+) \{(-?\d+) (-?\d+)\} (R0|MX|MY|R180|R90|R270|MXR90|MYR90)$", line)
    if not m:
        break  # cells come first; the net lines after them are huge
    inst, master, x, y, o = m[1].strip("{}"), m[2], int(m[3]), int(m[4]), m[5]
    if master.startswith("sky130_sram"):
        for l in range(4):
            add_shape(("SRAM", l, x, y, x+683100, y+416540), False)
    else:
        add_inst(inst, master, x, y, o, False)
rows, section, net, header = [], None, None, False
for line in open(run / "edit.def"):
    if line.startswith("ROW "):
        p = line.split()
        rows.append((int(p[4]), int(p[3]), int(p[7]), p[5]))
    if line.startswith(("SPECIALNETS ", "NETS ")):
        section = line.split()[0]
        continue
    if line.startswith("END "):
        section = None
        continue
    if not section:
        continue
    if line.startswith("    - "):
        net, header = line.split()[1], True
    if header and section == "NETS":
        for a, b in re.findall(r"\( (\S+) (\S+) \)", line.split(" + ")[0]):
            conn[a.replace("\\", "")][b] = net
    if " + " in line and "ROUTED" not in line:
        header = False
    if "ROUTED " not in line and "NEW " not in line:
        continue
    header = False
    raw = line.replace("+ ROUTED", "NEW").strip().rstrip(";").strip()
    p = raw.split()
    k = p.index("(")
    e = p.index(")", k)
    x, y, rest = int(p[k+1]), int(p[k+2]), p[e+1:]
    if section == "SPECIALNETS":
        if rest and rest[0] == "(":
            l, w = int(p[1][3])-1, int(p[2])//2
            if not w:
                continue
            X = x if rest[1] == "*" else int(rest[1])
            Y = y if rest[2] == "*" else int(rest[2])
            if x == X:
                add_shape(("PG", l, x-w, min(y, Y), x+w, max(y, Y)), False)
            else:
                add_shape(("PG", l, min(x, X), y-w, max(x, X), y+w), False)
        else:
            for l, (a, b) in PG_VIA.items():
                add_shape(("PG", l, x-a, y-b, x+a, y+b), False)
        continue
    if not rest:
        continue
    if rest[0] == "(":
        X = x if rest[1] == "*" else int(rest[1])
        Y = y if rest[2] == "*" else int(rest[2])
        ea, eb = p[k+3] if e-k == 4 else "", rest[3] if rest[3] != ")" else ""
        if (X, Y) < (x, y):
            x, y, X, Y, ea, eb = X, Y, x, y, eb, ea
        add_elem(net, ("seg", int(p[1][3])-1, x, y, X, Y, raw, ea, eb), False)
    elif rest[0] == "RECT":
        add_elem(net, ("rect", int(p[1][3])-1, x, y, tuple(map(int, rest[2:6])), raw), False)
    else:
        add_elem(net, ("via", rest[0], x, y, raw), False)
journal.clear()
print("loaded", len(insts), "cells", len(elems), "nets", round(time.time()-t0), "s", flush=True)


# ---- wires
def raw_of(e):
    return e[6] if e[0] == "seg" else e[-1]


def layers_of(e):
    return SPAN[e[1][:4]] if e[0] == "via" else (e[1],)


def wire(l, x, y, X, Y, ea="", eb=""):
    if (X, Y) < (x, y):
        x, y, X, Y, ea, eb = X, Y, x, y, eb, ea
    a, b = " ".join(filter(None, (str(x), str(y), ea))), " ".join(filter(None, (str(X), str(Y), eb)))
    return "seg", l, x, y, X, Y, f"NEW met{l+1} ( {a} ) ( {b} )", ea, eb


def via_at(v, x, y):
    return "via", v, x, y, f"NEW {'li1' if v[0] == 'L' else 'met'+v[1]} ( {x} {y} ) {v}"


def touching(net, l, x, y):
    out = []
    for k, e in elems[net].items():
        if e[0] == "seg":
            if e[1] == l and e[2] <= x <= e[4] and e[3] <= y <= e[5]:
                out.append(k)
        elif e[0] == "via" and l in layers_of(e) and e[2] == x and e[3] == y:
            out.append(k)
    return out


def drop_patches(net, l, x, y):
    for q in [q for q, g in elems[net].items() if g[0] == "rect" and g[1] == l and g[2] == x and g[3] == y]:
        del_elem(net, q)


def detach(net, rects):
    """Remove the contacts of a pin and the wire that only led to it."""
    hit = [k for k, e in elems[net].items() if e[0] == "via" and e[1][:4] == "L1M1"
           and any(r[0] <= e[2] <= r[2] and r[1] <= e[3] <= r[3] for r in rects)]
    for k in hit:
        e = elems[net][k]
        del_elem(net, k)
        l, x, y, budget = 0, e[2], e[3], PRUNE
        while True:
            t = touching(net, l, x, y)
            if not t:
                drop_patches(net, l, x, y)
            if len(t) != 1:
                break
            if l == 0 and any(s[0] == "CELL" and s[1] == 0 and s[2] <= x <= s[4] and s[3] <= y <= s[5]
                              for s in bins[x//TILE, y//TILE]):
                break
            f = elems[net][t[0]]
            if f[0] == "via":
                if f[1][:4] == "L1M1":
                    break
                del_elem(net, t[0])
                drop_patches(net, l, x, y)
                l = next(m for m in layers_of(f) if m != l)
                continue
            if (x, y) not in ((f[2], f[3]), (f[4], f[5])):
                break
            budget -= f[4]-f[2]+f[5]-f[3]
            if budget < 0:
                break
            del_elem(net, t[0])
            drop_patches(net, l, x, y)
            x, y = (f[4], f[5]) if (x, y) == (f[2], f[3]) else (f[2], f[3])
    return bool(hit)


def conflicts(new_elems, own):
    """Same-net spacing, cut spacing and minimum area of a proposed stub: offending (layer, rectangle)."""
    new = [m for e in new_elems for m in metal(e)]
    cover = defaultdict(list)
    for m in new:
        cover[m[0]].append(m[1:])
    for s in own:
        cover[s[1]].append(s[2:])
    bad = []
    for l, *a in new:
        for b in cover[l]:
            gx, gy = max(a[0]-b[2], b[0]-a[2], 0), max(a[1]-b[3], b[1]-a[3], 0)
            if not (gx or gy) or gx*gx+gy*gy >= SP[l]**2:
                continue
            X = sorted((max(a[0], b[0]), min(a[2], b[2])))
            Y = sorted((max(a[1], b[1]), min(a[3], b[3])))
            dx, dy = X[1]-X[0], Y[1]-Y[0]
            pts = [(X[0]+u, Y[0]+v) for u in {2, dx//2, dx-2} for v in {2, dy//4, dy//2, 3*dy//4, dy-2}]
            pts += [(X[0]+u, Y[0]+v) for u in {dx//4, 3*dx//4} for v in {2, dy-2}]
            if not all(any(c[0] <= x <= c[2] and c[1] <= y <= c[3] for c in cover[l]) for x, y in pts):
                bad.append((l, tuple(a)))

    def meet(r, o):
        return r[0] <= o[2] and r[2] >= o[0] and r[1] <= o[3] and r[3] >= o[1]
    for l in {m[0] for m in new}:
        left = [m[1:] for m in new if m[0] == l]
        old = [s[2:] for s in own if s[1] == l]
        while left:
            part, grow = [left.pop()], True
            while grow:
                grow = [r for r in left if any(meet(r, q) for q in part)]
                part += grow
                left = [r for r in left if r not in grow]
            if any(meet(r, o) for r in part for o in old):
                continue
            wide = (max(r[2] for r in part)-min(r[0] for r in part))*min(r[3]-r[1] for r in part)
            tall = (max(r[3] for r in part)-min(r[1] for r in part))*min(r[2]-r[0] for r in part)
            if max(wide, tall) < AREA[l]:
                bad += [(l, r) for r in part]
    vias = [e for e in new_elems if e[0] == "via"]
    for i, u in enumerate(vias):
        for v in vias[:i]:
            if u[1][:4] == v[1][:4] and max(abs(u[2]-v[2]), abs(u[3]-v[3])) < CUT[u[1][:4]]:
                bad += [(m[0], m[1:]) for m in metal(u)]
    return bad


def centre(rects):
    return sum(r[0]+r[2] for r in rects)//(2*len(rects)), sum(r[1]+r[3] for r in rects)//(2*len(rects))


def route(net, start, goal_rects=None, radius=6000):
    """Stub from a pin (li1 rectangles) to the net's existing metal, or to another pin. None if there is no clean one."""
    cx, cy = centre(start)
    x0, x1, y0, y1 = cx-radius, cx+radius, cy-radius, cy+radius
    if goal_rects:
        gx, gy = centre(goal_rects)
        m = radius//2
        x0, x1, y0, y1 = min(cx, gx)-m, max(cx, gx)+m, min(cy, gy)-m, max(cy, gy)+m
    box = {r for i in range((x0-3000)//TILE, (x1+3000)//TILE+1) for j in range((y0-3000)//TILE, (y1+3000)//TILE+1)
           for r in bins.get((i, j), ()) if r[2] < x1+500 and r[4] > x0-500 and r[3] < y1+500 and r[5] > y0-500}
    near, own = [r for r in box if r[0] != net], [r for r in box if r[0] == net]
    mine, spots = [], []
    if not goal_rects:
        for k, e in elems[net].items():
            if e[0] == "seg" and e[1] < 4 and e[2] <= x1 and e[4] >= x0 and e[3] <= y1 and e[5] >= y0:
                mine.append((k, e))
            elif e[0] == "via" and x0 <= e[2] <= x1 and y0 <= e[3] <= y1:
                spots.append(e)
        if not mine and not spots:
            return None

    def fit(rects):
        return [(r[0]+85, r[1]+85, r[2]-85, r[3]-85) for r in rects if r[2]-r[0] >= 170 and r[3]-r[1] >= 170]
    S, G = fit(start), fit(goal_rects or [])
    ax = {v for r in S+G for v in (r[0], r[2], (r[0]+r[2])//10*5)}
    ay = {v for r in S+G for v in (r[1], r[3], (r[1]+r[3])//10*5)}
    xs = sorted({*range(x0//STEP*STEP, x1, STEP), *ax, *(v for _, e in mine for v in (e[2], e[4]) if x0 <= v <= x1), *(e[2] for e in spots)})
    ys = sorted({*range(y0//STEP*STEP, y1, STEP), *ay, *(v for _, e in mine for v in (e[3], e[5]) if y0 <= v <= y1), *(e[3] for e in spots)})
    ix, iy = {v: i for i, v in enumerate(xs)}, {v: i for i, v in enumerate(ys)}

    def cells(r, hx, hy, sp):
        i0, i1 = bisect.bisect_right(xs, r[0]-hx-sp), bisect.bisect_left(xs, r[2]+hx+sp)
        j0, j1 = bisect.bisect_right(ys, r[1]-hy-sp), bisect.bisect_left(ys, r[3]+hy+sp)
        return ((i, j) for i in range(i0, i1) for j in range(j0, j1))
    bad = {}

    def blocked(kind, l):
        if (kind, l) not in bad:
            t = bad[kind, l] = set()
            hx, hy = BOX[kind][l]
            for r in near:
                if r[1] == l:
                    t.update(cells(r[2:], hx, hy, SP[l]))
        return bad[kind, l]
    old_cuts = [(e[1][:4], e[2], e[3]) for e in elems[net].values()
                if e[0] == "via" and x0-500 <= e[2] <= x1+500 and y0-500 <= e[3] <= y1+500]

    def cut_ok(kind, i, j):
        return all(max(abs(c[1]-xs[i]), abs(c[2]-ys[j])) >= CUT[kind] for c in old_cuts if c[0] == kind)

    def contacts(R):
        return {(i, j) for r in R for i in range(bisect.bisect_left(xs, r[0]), bisect.bisect_right(xs, r[2]))
                for j in range(bisect.bisect_left(ys, r[1]), bisect.bisect_right(ys, r[3]))
                if (i, j) not in blocked("L1M1", 0) and cut_ok("L1M1", i, j)}
    first = contacts(S)
    land = contacts(G) if G else set()
    if not first:
        return None
    goal = {(0, *c): None for c in land}
    for k, e in mine:
        if e[2] == e[4]:
            i = ix.get(e[2])
            if i is not None:
                for j in range(bisect.bisect_left(ys, e[3]), bisect.bisect_right(ys, e[5])):
                    goal.setdefault((e[1], i, j), k)
        else:
            j = iy.get(e[3])
            if j is not None:
                for i in range(bisect.bisect_left(xs, e[2]), bisect.bisect_right(xs, e[4])):
                    goal.setdefault((e[1], i, j), k)
    for e in spots:
        for l in layers_of(e):
            if l < 4:
                goal.setdefault((l, ix[e[2]], iy[e[3]]), None)
    if not goal:
        return None
    penalty = defaultdict(int)
    for attempt in range(12):
        q, cost, prev = [], {}, {}
        for c in first:
            u = (0, *c)
            cost[u] = penalty.get(u, 0)
            prev[u] = None
            q.append((cost[u], u))
        heapq.heapify(q)
        end = None
        while q:
            g, u = heapq.heappop(q)
            if g != cost[u]:
                continue
            if u in goal:
                end = u
                break
            l, i, j = u
            nxt = []
            for I, J in ((i-1, j), (i+1, j), (i, j-1), (i, j+1)):
                if 0 <= I < len(xs) and 0 <= J < len(ys) and (I, J) not in blocked("wire", l):
                    nxt.append(((l, I, J), abs(xs[I]-xs[i])+abs(ys[J]-ys[j])))
            for L, k in ((l+1, l), (l-1, l-1)):
                if 0 <= k < 3:
                    v = VIAS[k][:4]
                    if (i, j) not in blocked(v, k) and (i, j) not in blocked(v, k+1) and cut_ok(v, i, j):
                        nxt.append(((L, i, j), 700))
            for v, c in nxt:
                c += penalty.get(v, 0)
                if g+c < cost.get(v, 1 << 60):
                    cost[v] = g+c
                    prev[v] = u
                    heapq.heappush(q, (g+c, v))
        if end is None:
            return None
        path = [end]
        while prev[path[-1]]:
            path.append(prev[path[-1]])
        path.reverse()
        pts = [(l, xs[i], ys[j]) for l, i, j in path]
        out = [via_at("L1M1_PR_MR", pts[0][1], pts[0][2])]
        k = 0
        while k < len(pts)-1:
            a, m = pts[k], k+1
            if pts[m][0] != a[0]:
                out.append(via_at(VIAS[min(a[0], pts[m][0])], a[1], a[2]))
                k = m
                continue
            d = 1 if pts[m][1] != a[1] else 2
            while m+1 < len(pts) and pts[m+1][0] == a[0] and pts[m+1][3-d] == a[3-d]:
                m += 1
            out.append(wire(a[0], a[1], a[2], pts[m][1], pts[m][2]))
            k = m
        if end[0] == 0 and end[1:] in land:
            out.append(via_at("L1M1_PR_MR", pts[-1][1], pts[-1][2]))
        wrong = conflicts(out, own)
        if not wrong:
            break
        for l, r in wrong:
            for i, j in cells(r, 0, 0, 1):
                penalty[l, i, j] += 400
    else:
        return None
    k, (l, x, y) = goal[end], pts[-1]
    if k is not None:
        e = elems[net][k]
        if (x, y) not in ((e[2], e[3]), (e[4], e[5])):  # the junction becomes a wire vertex
            del_elem(net, k)
            add_elem(net, wire(l, e[2], e[3], x, y, e[7], ""))
            add_elem(net, wire(l, x, y, e[4], e[5], "", e[8]))
    for e in out:
        add_elem(net, e)
    return cost[end]


# ---- edits
row_at = defaultdict(list)
for ry, rx, n, ro in rows:
    row_at[ry].append((rx, n, ro))
ORI = {"N": ("R0", "MY"), "FS": ("MX", "R180"), "FN": ("MY", "R0"), "S": ("R180", "MX")}
edits, touched = [], set()


def sites(x, y, master, reach):
    w = macros[master]["size"][0]
    out = []
    for ry in row_at:
        if abs(ry-y) > reach:
            continue
        taken = [b for b in busy[ry] if b[0] < x+reach+w and b[1] > x-reach-w]
        for rx, n, ro in row_at[ry]:
            for i in range(max(0, (x-reach-rx)//460), min(n-w//460, (x+reach-rx)//460)+1):
                sx = rx+460*i
                if all(b[1] <= sx or b[0] >= sx+w for b in taken):
                    out.append((abs(sx+w//2-x)+abs(ry+1360-y), sx, ry, ro))
    return sorted(out)


def put(inst, master, x, y, links, tries=30, reach=14000):
    """Place one cell near (x, y); links = [(pin, net, goal rectangles or None)]. All stubs or nothing."""
    options = sites(x, y, master, reach)[:tries]
    for radius in (6000, 13000):
        for _, sx, sy, ro in options if radius == 6000 else options[:6]:
            for o in ORI[ro]:
                mark = len(journal)
                add_inst(inst, master, sx, sy, o)
                if all(route(net, pin_rects(inst, pin), goal, radius) is not None for pin, net, goal in links):
                    edits.append(("INST", inst, master, sx, sy, o))
                    edits.extend(("CONN", inst, pin, net) for pin, net, _ in links)
                    touched.update(net for _, net, _ in links)
                    return True
                undo(mark)
    return False


def do(op, tag):
    kind, inst = op[:2]
    if kind == "swap":
        a, b = conn[inst]["A"], conn[inst]["X"]
        ra, rb = pin_rects(inst, "A"), pin_rects(inst, "X")
        if not detach(a, ra) or not detach(b, rb):
            return "pin contact not found"
        x, y = centre(ra+rb)
        del_inst(inst)
        edits.append(("DEL", inst))
        touched.update((a, b))
        if not put(tag, op[2], x, y, [("A", a, None), ("X", b, None)]):
            return "no site"
        conn[tag] = {"A": a, "X": b}
        return ""
    if kind == "insert":
        pin, master = op[2:]
        n, r = conn[inst][pin], pin_rects(inst, pin)
        if not detach(n, r):
            return "pin contact not found"
        new = tag+"_n"
        edits.extend([("NET", new), ("CONN", inst, pin, new)])
        touched.add(n)
        if not put(tag, master, *centre(r), [("A", new, r), ("X", n, None)]):
            return "no site"
        conn[inst][pin] = new
        conn[tag] = {"A": new, "X": n}
        return ""
    if kind == "delay":
        pin, master, count = op[2:]
        n, r = conn[inst][pin], pin_rects(inst, pin)
        if not detach(n, r):
            return "pin contact not found"
        touched.add(n)
        src, goal = n, None
        for k in range(count):
            cell, out = f"{tag}_{k}", f"{tag}_n{k}"
            edits.append(("NET", out))
            links = [("A", src, goal)] + ([("X", out, r)] if k == count-1 else [])
            if not put(cell, master, *centre(r), links, reach=20000):
                return f"no site for delay {k}"
            conn[cell] = {"A": src, "X": out}
            src, goal = out, pin_rects(cell, "X")
        edits.append(("CONN", inst, pin, src))
        conn[inst][pin] = src
        return ""
    raise ValueError(op)


ops = json.load(open(run / "ops.json"))
report = []
for k, op in enumerate(ops):
    mark, e0, t1 = len(journal), len(edits), set(touched)
    try:
        why = do(op, f"{run.name[4:]}_{op[0][0]}{k}")
    except KeyError as x:
        why = f"missing {x}"
    if why:
        undo(mark)
        del edits[e0:]
        touched.clear()
        touched.update(t1)
    else:
        journal.clear()
    report.append(op+[why])
    if k % 100 == 0:
        print(k, "failed", sum(bool(r[-1]) for r in report), round(time.time()-t0), "s", flush=True)
json.dump(report, open(run / "eco.log.json", "w"), indent=0)
with open(run / "edits.tsv", "w") as f:
    for e in edits:
        print(*e, sep="\t", file=f)
with open(run / "patch.def", "w") as f:
    for n in sorted(touched | {e[1] for e in edits if e[0] == "NET"}):
        print("    -", n, file=f)
        for e in elems[n].values():
            print("     ", raw_of(e), file=f)
bad = [r for r in report if r[-1]]
print("done", len(ops), "failed", len(bad), round(time.time()-t0), "s", bad[:40])
