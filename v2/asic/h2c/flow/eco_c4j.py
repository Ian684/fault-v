"""Local timing repair on a clean routed layout: every edit is one cell and a few short met1..met4 stubs.

eco_c4j.py <run dir: edit.def, after, ops.json> <standard-cell LEF> <eco_path.so>   writes edits.tsv, patch.def, eco.log.json

ops:
  ["swap", inst, new master]            replace a buffer; its input and output nets keep their names
  ["insert", inst, pin, buffer master]  driver pin -> new net -> buffer -> the old net
  ["delay", inst, pin, master, count]   old net -> count delay cells -> load pin
An edit that finds no legal site and stubs is undone completely and reported. Wires are only removed from the edited pin back
to the next junction, at most PRUNE nm. Same spacing model as hook_c4j.py; the real check is check_drc after import.
"""
import bisect
import collections
from collections import defaultdict
import ctypes
import gc
import json
import os
import pickle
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
TILE, STEP, PRUNE, TRIM = 10000, 85, 4000, 1500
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


def clear_end(net, key, x, y):
    """Shorten a long wire that ends on the released pin, up to TRIM nm but not past anything attached to it."""
    f = elems[net][key]
    l, d = f[1], (1 if f[4] > f[2] else 0, 1 if f[5] > f[3] else 0)
    at = [abs(g[2]-x)+abs(g[3]-y) for k, g in elems[net].items() if k != key and l in layers_of(g)
          and f[2] <= g[2] <= f[4] and f[3] <= g[3] <= f[5]]
    at += [abs(g[4]-x)+abs(g[5]-y) for k, g in elems[net].items() if k != key and g[0] == "seg" and g[1] == l
           and f[2] <= g[4] <= f[4] and f[3] <= g[5] <= f[5]]
    cut = min([TRIM]+[v for v in at if v > 0])
    if cut < 400 or cut >= f[4]-f[2]+f[5]-f[3]:
        return
    low = (x, y) == (f[2], f[3])
    del_elem(net, key)
    if low:
        add_elem(net, wire(l, x+d[0]*cut, y+d[1]*cut, f[4], f[5], "", f[8]))
    else:
        add_elem(net, wire(l, f[2], f[3], x-d[0]*cut, y-d[1]*cut, f[7], ""))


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
                clear_end(net, t[0], x, y)
                break
            del_elem(net, t[0])
            drop_patches(net, l, x, y)
            x, y = (f[4], f[5]) if (x, y) == (f[2], f[3]) else (f[2], f[3])
    return bool(hit)


def area(rects):
    """Area of the union."""
    xs = sorted({v for r in rects for v in (r[0], r[2])})
    total = 0
    for x, X in zip(xs, xs[1:]):
        end = None
        for y, Y in sorted((r[1], r[3]) for r in rects if r[0] <= x and r[2] >= X):
            y = y if end is None else max(y, end)
            if Y > y:
                total += (X-x)*(Y-y)
                end = Y
    return total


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
            if area(part) < AREA[l]:
                bad += [(l, r) for r in part]
    vias = [e for e in new_elems if e[0] == "via"]
    for i, u in enumerate(vias):
        for v in vias[:i]:
            if u[1][:4] == v[1][:4] and max(abs(u[2]-v[2]), abs(u[3]-v[3])) < CUT[u[1][:4]]:
                bad += [(m[0], m[1:]) for m in metal(u)]
    return bad


def centre(rects):
    return sum(r[0]+r[2] for r in rects)//(2*len(rects)), sum(r[1]+r[3] for r in rects)//(2*len(rects))


def arr(v):
    return (ctypes.c_int*max(1, len(v)))(*v)


KIND = {"L1M1": 0, "M1M2": 1, "M2M3": 2, "M3M4": 3}
CUTS = arr([CUT[k] for k in KIND])
HALF = {c: arr([v for l in range(4) for v in BOX["wire"][l]] + [*pad(c, 0)]
               + [v for k, n in enumerate(VIAS) for l in (k, k+1) for v in BOX[n[:4]][l]]) for c in ("L1M1_PR_MR", "L1M1_PR_M")}
WHY = collections.Counter()
PATH, TARGET = arr([0]*12000), ctypes.c_int()
LIB = ctypes.CDLL(sys.argv[3])


def route(net, start, goal_rects=None, radius=6000):
    """Stub from a pin (li1 rectangles) to the net's existing metal, or to another pin. None if there is no clean one."""
    cx, cy = centre(start)
    x0, x1, y0, y1 = cx-radius, cx+radius, cy-radius, cy+radius
    if goal_rects:
        gx, gy = centre(goal_rects)
        m = min(radius, 6000)
        x0, x1, y0, y1 = min(cx, gx)-m, max(cx, gx)+m, min(cy, gy)-m, max(cy, gy)+m
    box = {r for i in range((x0-3000)//TILE, (x1+3000)//TILE+1) for j in range((y0-3000)//TILE, (y1+3000)//TILE+1)
           for r in bins.get((i, j), ()) if r[2] < x1+500 and r[4] > x0-500 and r[3] < y1+500 and r[5] > y0-500}
    near, own = [r for r in box if r[0] != net and r[1] < 4], [r for r in box if r[0] == net]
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
    old_cuts = [(KIND[e[1][:4]], e[2], e[3]) for e in elems[net].values()
                if e[0] == "via" and e[1][:4] in KIND and x0-500 <= e[2] <= x1+500 and y0-500 <= e[3] <= y1+500]
    points = [(l, e[2], e[3]) for e in spots for l in layers_of(e) if l < 4]
    contact = "L1M1_PR_MR"
    fixed = [len(xs), arr(xs), len(ys), arr(ys), len(near), arr([v for r in near for v in r[1:]]), HALF[contact], len(old_cuts), arr(sum(old_cuts, ())),
             CUTS, len(S), arr(sum(S, ())), len(G), arr(sum(G, ())), len(mine), arr([v for _, e in mine for v in e[1:6]]),
             len(points), arr(sum(points, ()))]
    pens = []
    for attempt in range(12):
        n = LIB.find_path(*fixed, len(pens)//5, arr(pens), 4000, PATH, ctypes.byref(TARGET))
        if n < 0 and contact == "L1M1_PR_MR" and not pens:  # try the contact with the tall met1 pad
            contact = "L1M1_PR_M"
            fixed[6] = HALF[contact]
            n = LIB.find_path(*fixed, 0, arr(pens), 4000, PATH, ctypes.byref(TARGET))
        if n <= 0:
            WHY[{0: "no path", -1: "pin blocked", -2: "target blocked"}[n], bool(goal_rects)] += 1
            return None
        pts = [(PATH[3*i], xs[PATH[3*i+1]], ys[PATH[3*i+2]]) for i in range(n)]
        out = [via_at(contact, pts[0][1], pts[0][2])]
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
        if TARGET.value == -2:
            out.append(via_at(contact, pts[-1][1], pts[-1][2]))
        wrong = conflicts(out, own)
        if not wrong:
            break
        for l, r in wrong:
            pens += [l, *r]
    else:
        WHY["own spacing", bool(goal_rects)] += 1
        return None
    l, x, y = pts[-1]
    if TARGET.value >= 0:
        k, e = mine[TARGET.value]
        if (x, y) not in ((e[2], e[3]), (e[4], e[5])):  # the junction becomes a wire vertex
            del_elem(net, k)
            add_elem(net, wire(l, e[2], e[3], x, y, e[7], ""))
            add_elem(net, wire(l, x, y, e[4], e[5], "", e[8]))
    for e in out:
        add_elem(net, e)
    return len(out)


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


def spread(options, tries):
    """Nearest first, but not the same gap over and over."""
    kept, rest = [], []
    for o in options:
        (rest if any(o[2] == k[2] and abs(o[1]-k[1]) < 1400 for k in kept) else kept).append(o)
        if len(kept) == tries:
            break
    return kept


def put(inst, master, x, y, links, tries=25, reach=16000):
    """Place one cell near (x, y); links = [(pin, net, goal rectangles or None)]. All stubs or nothing."""
    WHY.clear()
    options = [(sx, sy, o) for _, sx, sy, ro in spread(sites(x, y, master, reach), 400) for o in ORI[ro]]
    for radius in (6000, 13000):
        used = 0
        for sx, sy, o in options:
            mark, blocked = len(journal), sum(v for k, v in WHY.items() if k[0] == "pin blocked")
            add_inst(inst, master, sx, sy, o)
            if all(route(net, pin_rects(inst, pin), goal, radius) is not None for pin, net, goal in links):
                edits.append(("INST", inst, master, sx, sy, o))
                edits.extend(("CONN", inst, pin, net) for pin, net, _ in links)
                touched.update(net for _, net, _ in links)
                return True
            undo(mark)
            if WHY["target blocked", True] >= 2:  # the fixed pin has no legal contact, whatever the site
                return False
            # a site whose own pin lies under foreign metal costs nothing; count only real path searches
            used += sum(v for k, v in WHY.items() if k[0] == "pin blocked") == blocked
            if used >= tries:
                break
        if not links[0][2] is None and radius == 6000 and all(g for _, _, g in links):
            break  # pin-to-pin windows do not grow with the radius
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
            return f"no site {dict(WHY)}"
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
            return f"no site {dict(WHY)}"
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
            if not put(cell, master, *centre(goal or r), links, reach=60000):
                return f"no site for delay {k} {dict(WHY)}"
            edits.append(("CONN", cell, "X", out))
            conn[cell] = {"A": src, "X": out}
            src, goal = out, pin_rects(cell, "X")
        edits.append(("CONN", inst, pin, src))
        conn[inst][pin] = src
        return ""
    return "skipped"


row_cells = defaultdict(list)
for inst, (master, x, y, o) in insts.items():
    row_cells[y].append((x, inst))
for v in row_cells.values():
    v.sort()


def tidy(net):
    """Drop a contact left without met1 when its cell pin has another contact (the pin joined the two branches in li1)."""
    contacts = [(k, e) for k, e in elems[net].items() if e[0] == "via" and e[1][:4] == "L1M1"]
    for k, e in contacts:
        x, y = e[2:4]
        if k not in elems[net] or len(touching(net, 0, x, y)) > 1 or any(
                s[0] == "CELL" and s[1] == 0 and s[2] <= x <= s[4] and s[3] <= y <= s[5] for s in bins[x//TILE, y//TILE]):
            continue
        for ry in range((y-2720-81600)//2720*2720+81600, y+1, 2720):
            row = row_cells.get(ry, [])
            i = bisect.bisect(row, (x, "~"))-1
            inst = row[i][1] if i >= 0 else None
            if inst not in insts:
                continue
            for name in macros[insts[inst][0]]["pins"]:
                R = pin_rects(inst, name)
                if any(r[0] <= x <= r[2] and r[1] <= y <= r[3] for r in R) and any(
                        q != k and q in elems[net] and any(r[0] <= f[2] <= r[2] and r[1] <= f[3] <= r[3] for r in R) for q, f in contacts):
                    del_elem(net, k)
                    break
            if k not in elems[net]:
                break


def attempt(k, op):
    """Run one edit. Returns (reason, record); the record holds the element and cell changes for replay in the parent."""
    e0, t1, c1 = len(edits), set(touched), {i: dict(conn[i]) for i in (op[1],) if i in conn}
    journal.clear()
    try:
        why = do(op, f"{run.name[4:]}_{op[0][0]}{k}")
    except KeyError as x:
        why = f"missing {x}"
    if not why:
        for n in {j[1] for j in journal if j[0] in (put_elem, drop_elem)}:
            tidy(n)
    if why:
        undo(0)
        del edits[e0:]
        touched.clear()
        touched.update(t1)
        conn.update(c1)
        return why, None
    gone = [(j[1], j[2]) for j in journal if j[0] is put_elem]
    made = [(j[1], j[2]) for j in journal if j[0] is drop_elem]
    both = set(gone) & set(made)
    nets_of[k] = sorted({n for n, _ in gone+made})
    return "", dict(nets=nets_of[k], rm=[g for g in gone if g not in both], add=[(n, q, elems[n][q]) for n, q in made if (n, q) not in both],
                    edits=edits[e0:])


def replay(rec, keys):
    """Apply a worker's edit here. False if another edit already changed one of its wires."""
    if any(keys.get((n, q), q) not in elems[n] for n, q in rec["rm"]):
        return False
    for n, q in rec["rm"]:
        del_elem(n, keys.get((n, q), q))
        touched.add(n)
    for n, q, e in rec["add"]:
        add_elem(n, e)
        keys[n, q] = serial[0]
        touched.add(n)
    for e in rec["edits"]:
        if e[0] == "DEL":
            del_inst(e[1])
        elif e[0] == "INST":
            add_inst(*e[1:])
        elif e[0] == "CONN":
            conn[e[1]][e[2]] = e[3]
    edits.extend(rec["edits"])
    return True


nets_of = {}


ops = json.load(open(run / "ops.json"))
report = [op+["not run"] for op in ops]
WORKERS, EDGE = 6, 60000
where = {k: insts[op[1]][1] for k, op in enumerate(ops) if op[1] in insts}
order = sorted(where, key=where.get)
cutsx = [where[order[len(order)*w//WORKERS]] for w in range(1, WORKERS)] if len(order) > 40 else []
zone = {k: bisect.bisect(cutsx, x) for k, x in where.items() if all(abs(x-c) > EDGE for c in cutsx)} if cutsx else {}
if zone:  # vertical strips cannot meet: an edit reaches less than EDGE/2 from its cell
    gc.freeze()
    pids = []
    for w in range(WORKERS):
        pid = os.fork()
        if not pid:
            done = [(k, *attempt(k, ops[k])) for k in range(len(ops)) if zone.get(k) == w]
            pickle.dump(done, open(run / f"part{w}.pkl", "wb"))
            os._exit(0)
        pids.append(pid)
    assert all(os.waitpid(pid, 0)[1] == 0 for pid in pids), "worker failed"
    for w in range(WORKERS):
        keys = {}
        broken = False
        for k, why, rec in pickle.load(open(run / f"part{w}.pkl", "rb")):
            if why:
                report[k][-1] = why
            elif replay(rec, keys):
                report[k][-1] = ""
                nets_of[k] = rec["nets"]
            else:  # rerun below; later edits that build on it fail the same test
                report[k][-1] = "not run"
        (run / f"part{w}.pkl").unlink()
    print("strips done", collections.Counter(r[-1] for r in report).most_common(6), round(time.time()-t0), "s", flush=True)
for k, op in enumerate(ops):
    if report[k][-1] == "not run":
        report[k][-1] = attempt(k, op)[0]
json.dump(report, open(run / "eco.log.json", "w"), indent=0)
json.dump(nets_of, open(run / "eco.nets.json", "w"))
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
