"""Local timing repair on a clean routed layout: every edit is one cell and a few short met1..met4 stubs.

eco_c4j.py <run dir: edit.def, after, ops.json> <standard-cell LEF> <eco_path.so>   writes edits.tsv, patch.def, eco.log.json

ops:
  ["swap", inst, new master]            replace a buffer; its input and output nets keep their names
  ["insert", inst, pin, buffer master]  driver pin -> new net -> buffer -> the old net
  ["resize", inst, new master]          replace any cell by another drive strength (also the fallback of a failed insert)
  ["repeat", driver, net, buffer master, "near" | "half"]   cut a wire of the net and put a buffer there
  ["move", inst]                        same cell, another site with a gap on both sides
  ["net", name]  ["cell", name, master, x, y, reach, [[pin, net, "near"|"far"|"bare"|[cell, pin, layer]], ...]]  new net, new cell
  ["trunk", net, [[layer index, lowest, highest], ...], from, to]  ["join", net, [x0, y0, x1, y1]]   long wires
  ["remove", inst]                      a cell whose output reaches no load, with its output net
  ["delay", inst, pin, master, count]   old net -> count delay cells -> load pin
  ["any", inst, [edit, edit, ...]]      the first of these that finds room (inst: a cell near them)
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
        macros[name] = dict(size=None, met=[], pins=defaultdict(list), mpins=defaultdict(list))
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
        if pin and layer == "met1":
            macros[name]["mpins"][pin].append(r)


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
    if e[0] == "port":
        return [(e[1], *e[2:6])]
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
    for p in list(conn[inst]):
        link(inst, p, None)


netpins = defaultdict(set)     # net -> {(inst, pin)}


def link(inst, pin, net, log=True):
    """Connect a cell pin (net None: disconnect)."""
    old = conn[inst].pop(pin, None)
    if old is not None:
        netpins[old].discard((inst, pin))
    if net is not None:
        conn[inst][pin] = net
        netpins[net].add((inst, pin))
    if log:
        journal.append((link, inst, pin, old))


def undo(mark):
    while len(journal) > mark:
        f, *a = journal.pop()
        f(*a, log=False)


# ---- load
t0 = time.time()
srams = []
for line in open(run / "after"):
    m = re.match(r"(.*) (\S+) \{(-?\d+) (-?\d+)\} (R0|MX|MY|R180|R90|R270|MXR90|MYR90)$", line)
    if not m:
        break  # cells come first; the net lines after them are huge
    inst, master, x, y, o = m[1].strip("{}"), m[2], int(m[3]), int(m[4]), m[5]
    if master.startswith("sky130_sram"):
        srams.append((x, y, x+683100, y+416540))
        for l in range(4):
            add_shape(("SRAM", l, x, y, x+683100, y+416540), False)
    else:
        add_inst(inst, master, x, y, o, False)
rows, section, net, header = [], None, None, False
DIE = (0, 0, 1 << 30, 1 << 30)
for line in open(run / "edit.def"):
    if line.startswith("TRACKS X") and line.split()[8] == "met2":
        TRACK_X = int(line.split()[2])
    if line.startswith("TRACKS Y") and line.split()[8] == "met1":
        TRACK_Y = int(line.split()[2])
    if line.startswith("DIEAREA"):
        DIE = tuple(int(v) for v in re.findall(r"-?\d+", line))
    if line.startswith("ROW "):
        p = line.split()
        rows.append((int(p[4]), int(p[3]), int(p[7]), p[5]))
    if line.startswith("PINS "):
        section = "PINS"
        continue
    if section == "PINS":  # block pins: fixed metal of their net
        p = line.split()
        if line.startswith("    - "):
            net, boxes = p[p.index("NET")+1] if "SPECIAL" not in p else None, []
        elif net and p[:2] == ["+", "LAYER"]:
            boxes.append((int(p[2][3])-1, int(p[4]), int(p[5]), int(p[8]), int(p[9])))
        elif net and p[1] in ("PLACED", "FIXED"):
            for l, *b in boxes:
                add_elem(net, ("port", l, b[0]+int(p[3]), b[1]+int(p[4]), b[2]+int(p[3]), b[3]+int(p[4])), False)
        elif line.startswith("END "):
            section = None
        continue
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
for a, c in conn.items():
    for b, n in c.items():
        netpins[n].add((a, b))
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
        elif e[0] == "port":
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
            if f[0] == "port":
                break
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
            if not (gx or gy):  # joined: the overlap must not be a neck thinner than the minimum width
                ox = (max(a[0], b[0]), min(a[2], b[2]))
                oy = (max(a[1], b[1]), min(a[3], b[3]))
                if (ox[1]-ox[0])**2+(oy[1]-oy[0])**2 < (2*HW[l])**2 and not any(
                        c[0] <= ox[0]-35 and c[2] >= ox[1]+35 and c[1] <= oy[0]-35 and c[3] >= oy[1]+35
                        for c in cover[l]):
                    bad.append((l, tuple(a)))
                continue
            if gx*gx+gy*gy >= SP[l]**2:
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
HALF = {(c, d): arr([v for l in range(4) for v in BOX["wire"][l]] + [*pad(c, 0)]
               + [v for k, n in enumerate(VIAS) for l in (k, k+1) for v in BOX[n[:4]][l]] + [*pad(d, 0)])
        for c, d in (("L1M1_PR_MR",)*2, ("L1M1_PR_M",)*2, ("L1M1_PR_MR", "L1M1_PR_M"), ("L1M1_PR_M", "L1M1_PR_MR"))}
WHY = collections.Counter()
MAXPATH = 60000
PATH, TARGET, SOURCE = arr([0]*(3*MAXPATH)), ctypes.c_int(), ctypes.c_int()
LIB = ctypes.CDLL(sys.argv[3])


def line_of(e):
    """Centre line of a wire, or of a block pin inside the die, as a routing target."""
    if e[0] == "seg":
        return e
    _, l, x, y, X, Y = e
    x, y, X, Y = max(x, DIE[0]), max(y, DIE[1]), min(X, DIE[2]), min(Y, DIE[3])
    cx, cy, w = (x+X)//10*5, (y+Y)//10*5, HW[l]
    return ("seg", l, cx, y+w, cx, Y-w) if l % 2 else ("seg", l, x+w, cy, X-w, cy)


def route(net, start, goal_rects=None, radius=6000, only=None, window=None, coarse=False, source=None, skin=()):
    """Stub from a pin (li1 rectangles) to the net's existing metal, or to another pin. None if there is no clean one.

    window: search box instead of a square around the pin. coarse: routing tracks as grid, for long wires, True: prefer the
    layer directions, 1: any direction.
    source: element keys of one part of the net; the wire may start anywhere on it, and must end on `only`.
    skin: met1 rectangles of a cell pin that has no li1 (reset pins); the wire starts on them.
    """
    if window:
        x0, y0, x1, y1 = window
    else:
        cx, cy = centre(start)
        x0, x1, y0, y1 = cx-radius, cx+radius, cy-radius, cy+radius
    if goal_rects and not window:
        gx, gy = centre(goal_rects)
        m = min(radius, 6000)
        x0, x1, y0, y1 = min(cx, gx)-m, max(cx, gx)+m, min(cy, gy)-m, max(cy, gy)+m
    box = {r for i in range((x0-3000)//TILE, (x1+3000)//TILE+1) for j in range((y0-3000)//TILE, (y1+3000)//TILE+1)
           for r in bins.get((i, j), ()) if r[2] < x1+500 and r[4] > x0-500 and r[3] < y1+500 and r[5] > y0-500}
    wires, wire_keys = [], []
    for k in source or ():
        e = elems[net].get(k) if type(k) is int else None
        if e and e[0] in ("seg", "port") and e[1] < 4:
            wires.append(line_of(e)[1:6])
            wire_keys.append(k)
        elif e and e[0] == "via":
            for l in layers_of(e):
                if l < 4:
                    wires.append((l, e[2], e[3], e[2], e[3]))
                    wire_keys.append(None)
    near, own = [r for r in box if r[0] != net and r[1] < 4 and r[2:] not in skin], [r for r in box if r[0] == net]+[(net, 0, *r) for r in skin]
    for a, b, c, d in skin:
        x, y = (a+c)//10*5, (b+d)//10*5
        if min(c-a, d-b) >= 140:
            wires.append((0, a+70, y, c-70, y) if c-a > d-b else (0, x, b+70, x, d-70))
            wire_keys.append(None)
    mine, spots = [], []
    if not goal_rects:
        for k, e in elems[net].items():
            if only is not None and k not in only:
                continue
            if e[0] in ("seg", "port") and e[1] < 4 and e[2] <= x1 and e[4] >= x0 and e[3] <= y1 and e[5] >= y0:
                mine.append((k, line_of(e)))
            elif e[0] == "via" and x0 <= e[2] <= x1 and y0 <= e[3] <= y1:
                spots.append(e)
        if not mine and not spots:
            return None

    def fit(rects):
        return [(r[0]+85, r[1]+85, r[2]-85, r[3]-85) for r in rects if r[2]-r[0] >= 170 and r[3]-r[1] >= 170]
    S, G = fit(start), fit(goal_rects or [])
    ax = {v for r in S+G for v in (r[0], r[2], (r[0]+r[2])//10*5)}
    ay = {v for r in S+G for v in (r[1], r[3], (r[1]+r[3])//10*5)}
    if coarse:
        base = {*range((x0-TRACK_X)//460*460+460+TRACK_X, x1, 460)}, {*range((y0-TRACK_Y)//340*340+340+TRACK_Y, y1, 340)}
        for r in [*S, *G, *skin]:
            base[0].update(v for v in range((r[0]-1500)//STEP*STEP, r[2]+1500, STEP) if x0 <= v <= x1)
            base[1].update(v for v in range((r[1]-1500)//STEP*STEP, r[3]+1500, STEP) if y0 <= v <= y1)
    else:
        base = {*range(x0//STEP*STEP, x1, STEP), *range(x0//460*460+230, x1, 460)}, {*range(y0//STEP*STEP, y1, STEP)}
    ax |= {v for w in wires for v in (w[1], w[3]) if x0 <= v <= x1}
    ay |= {v for w in wires for v in (w[2], w[4]) if y0 <= v <= y1}
    xs = sorted({*base[0], *ax, *(v for _, e in mine for v in (e[2], e[4]) if x0 <= v <= x1), *(e[2] for e in spots)})
    ys = sorted({*base[1], *ay, *(v for _, e in mine for v in (e[3], e[5]) if y0 <= v <= y1), *(e[3] for e in spots)})
    old_cuts = [(KIND[e[1][:4]], e[2], e[3]) for e in elems[net].values()
                if e[0] == "via" and e[1][:4] in KIND and x0-500 <= e[2] <= x1+500 and y0-500 <= e[3] <= y1+500]
    points = [(l, e[2], e[3]) for e in spots for l in layers_of(e) if l < 4]
    contact = next(iter(HALF))
    fixed = [len(xs), arr(xs), len(ys), arr(ys), len(near), arr([v for r in near for v in r[1:]]), HALF[contact], len(old_cuts), arr(sum(old_cuts, ())),
             CUTS, len(S), arr(sum(S, ())), len(G), arr(sum(G, ())), len(mine), arr([v for _, e in mine for v in e[1:6]]),
             len(points), arr(sum(points, ()))]
    pens = []
    for attempt in range(12):
        extra = (MAXPATH, PATH, ctypes.byref(TARGET), len(wires), arr(sum(map(tuple, wires), ())), ctypes.byref(SOURCE), 4 if coarse is True else 1)
        SOURCE.value = -1
        n = LIB.find_path(*fixed, len(pens)//5, arr(pens), *extra)
        if n < 0 and not pens:  # the other contact shapes (wide or tall met1 pad) at either end
            for contact in list(HALF)[1:4 if goal_rects else 2]:
                fixed[6] = HALF[contact]
                n = LIB.find_path(*fixed, 0, arr(pens), *extra)
                if n >= 0:
                    break
        if n <= 0:
            WHY[{0: "no path", -1: "pin blocked", -2: "target blocked"}[n], bool(goal_rects)] += 1
            return None
        pts = [(PATH[3*i], xs[PATH[3*i+1]], ys[PATH[3*i+2]]) for i in range(n)]
        out = [via_at(contact[0], pts[0][1], pts[0][2])] if SOURCE.value < 0 else []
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
            out.append(via_at(contact[1], pts[-1][1], pts[-1][2]))
        wrong = conflicts(out, own)
        if not wrong:
            break
        for l, r in wrong:
            pens += [l, *r]
    else:
        WHY["own spacing", bool(goal_rects)] += 1
        return None
    joints = [(pts[-1], mine[TARGET.value][0])] if TARGET.value >= 0 else []
    if SOURCE.value >= 0 and wire_keys[SOURCE.value] is not None:
        joints.append((pts[0], wire_keys[SOURCE.value]))
    for (l, x, y), k in joints:  # the junction becomes a wire vertex
        e = elems[net].get(k)
        if e and e[0] == "seg" and (x, y) not in ((e[2], e[3]), (e[4], e[5])):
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


BLOCK = 48300  # the native router works in blocks of 7 GCells; a pin across a block edge can end up without an access point


def sites(x, y, master, reach, gap=0):
    w = macros[master]["size"][0]
    out = []
    for ry in row_at:
        if abs(ry-y) > reach:
            continue
        taken = [b for b in busy[ry] if b[0] < x+reach+w and b[1] > x-reach-w]
        for rx, n, ro in row_at[ry]:
            for i in range(max(0, (x-reach-rx)//460), min(n-w//460, (x+reach-rx)//460)+1):
                sx = rx+460*i
                if gap and (sx//BLOCK != (sx+w)//BLOCK or ry//BLOCK != (ry+2720)//BLOCK):
                    continue
                if all(b[1]+gap <= sx or b[0]-gap >= sx+w for b in taken):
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


def pieces(net):
    """Electrically separate parts of a net: lists of element keys. A cell pin joins every contact on it."""
    root = {}

    def find(a):
        while root[a] != a:
            root[a] = root[root[a]]
            a = root[a]
        return a
    grid, items = defaultdict(list), []
    for k, e in elems[net].items():
        items.append((k, metal(e), [(e[2], e[3])] if e[0] == "via" and e[1][:4] == "L1M1" else []))
    for inst, pin in netpins[net]:
        if inst in insts:
            m = macros[insts[inst][0]]
            items.append(((inst, pin), [(0, *place_rect(inst, r)) for r in m["mpins"].get(pin, [])],
                          [place_rect(inst, r) for r in m["pins"].get(pin, [])]))
    for k, shapes, li in items:
        root[k] = k
        for l, x, y, X, Y in shapes + [(-1, *(r if len(r) == 4 else r*2)) for r in li]:
            seen = set()
            for i in range(x//TILE, X//TILE+1):
                for j in range(y//TILE, Y//TILE+1):
                    for q, a, b, A, B in grid[l, i, j]:
                        if q not in seen and a <= X and A >= x and b <= Y and B >= y:
                            seen.add(q)
                            root[find(q)] = find(k)
                    grid[l, i, j].append((k, x, y, X, Y))
    out = defaultdict(list)
    for k, *_ in items:
        out[find(k)].append(k)
    return [v for v in out.values()]


def connect(net, inst, pin, radius):
    """Stub from the pin to every separate part of the net (a driver pin may have joined two branches inside the cell)."""
    for _ in range(4):
        apart = [p for p in pieces(net) if (inst, pin) not in p]
        if not apart:
            return True
        if route(net, pin_rects(inst, pin), None, radius, set(apart[0])) is None:
            return False
    return False


def far(net, inst, pin, room=8000):
    """Wire from a cell pin to the net's nearest other metal, in the box between them (block pins 90 um away)."""
    r = pin_rects(inst, pin)
    skin = () if r else tuple(place_rect(inst, q) for q in macros[insts[inst][0]]["mpins"][pin])
    cx, cy = centre(r or skin)
    ends = [line_of(e)[1:6] for e in elems[net].values() if e[0] in ("seg", "port") and e[1] < 4]
    if not ends:
        return False
    _, x, y, X, Y = min(ends, key=lambda e: max(e[1]-cx, cx-e[3], 0)+max(e[2]-cy, cy-e[4], 0))
    tx, ty = min(max(cx, x), X), min(max(cy, y), Y)
    box = min(cx, tx)-room, min(cy, ty)-room, max(cx, tx)+room, max(cy, ty)+room
    return route(net, r, window=box, coarse=True, skin=skin) is not None


def under(net, inst, pin, top):
    """The wires a cell pin collects charge from while layer `top` is etched: joined to it by metal up to `top`."""
    rects = pin_rects(inst, pin)
    low = {k: [m for m in metal(e) if m[0] <= top] for k, e in elems[net].items()}
    found = [k for k, e in elems[net].items() if e[0] == "via" and e[1][:4] == "L1M1" and any(r[0] <= e[2] <= r[2] and r[1] <= e[3] <= r[3] for r in rects)]
    for k in found:  # grows while it runs
        found += [q for q, shapes in low.items() if q not in found and any(
            a[0] == b[0] and a[1] <= b[3] and a[3] >= b[1] and a[2] <= b[4] and a[4] >= b[2] for a in low[k] for b in shapes)]
    return set(found)


def join(net, box, coarse=True):
    """Connect the parts of a net that reach into the box, on the routing tracks."""
    for _ in range(6):
        parts = []
        for p in pieces(net):
            inside = []
            for k in p:
                if type(k) is int:
                    inside += [m[1] <= box[2] and m[3] >= box[0] and m[2] <= box[3] and m[4] >= box[1] for m in metal(elems[net][k])]
                elif k[0] in insts:
                    inside += [r[0] <= box[2] and r[2] >= box[0] and r[1] <= box[3] and r[3] >= box[1] for r in pin_rects(*k)]
            if any(inside):
                parts.append(p)
        if len(parts) < 2:
            return ""
        parts.sort(key=len)
        a, rest = parts[0], [k for p in parts[1:] for k in p]
        bare = [k for k in rest if type(k) is not int]
        if not any(type(k) is int for k in rest):  # both ends are cell pins without a wire yet
            goal = [r for k in bare for r in pin_rects(*k)]
            ok = route(net, [r for k in a if type(k) is not int for r in pin_rects(*k)], goal, window=box, coarse=coarse)
        else:
            pins = [r for k in a if type(k) is not int and k[0] in insts for r in pin_rects(*k)] if not any(type(k) is int for k in a) else []
            ok = route(net, pins, window=box, coarse=coarse, only={k for k in rest if type(k) is int}, source=set(a) if not pins else None)
        if ok is None:
            return f"join: no path {dict(WHY)}"
        touched.add(net)
    return "join: still open"


def open_pin(rects):
    """True if some contact with a legal met1 pad fits on the pin (own metal is not there yet)."""
    for a, b, c, d in rects:
        for x in {*range(a+85, c-84, STEP), (a+c)//10*5}:
            for y in {*range(b+85, d-84, STEP), (b+d)//10*5}:
                if x-85 < a or x+85 > c or y-85 < b or y+85 > d:
                    continue
                for v in ("L1M1_PR_MR", "L1M1_PR_M"):
                    hx, hy = pad(v, 0)
                    if not any(s[1] == 0 and s[2] < x+hx+140 and s[4] > x-hx-140 and s[3] < y+hy+140 and s[5] > y-hy-140
                               for i in range((x-400)//TILE, (x+400)//TILE+1) for j in range((y-400)//TILE, (y+400)//TILE+1)
                               for s in bins.get((i, j), ())):
                        return True
    return False


def clash(master, x, y, o):
    w, h = macros[master]["size"]
    for l, a, b, c, d in macros[master]["met"]:
        if b < 300 or d > h-300:  # supply rails
            continue
        if o in ("MY", "R180"):
            a, c = w-c, w-a
        if o in ("MX", "R180"):
            b, d = h-d, h-b
        X0, Y0, X1, Y1 = x+a-140, y+b-140, x+c+140, y+d+140
        if any(s[1] == l and s[0] not in ("PG", "CELL") and s[2] < X1 and s[4] > X0 and s[3] < Y1 and s[5] > Y0
               for i in range(X0//TILE, X1//TILE+1) for j in range(Y0//TILE, Y1//TILE+1) for s in bins.get((i, j), ())):
            return True
    return False


def put(inst, master, x, y, links, tries=25, reach=16000, later=None, gap=0, avoid=None):
    """Place one cell near (x, y); links = [(pin, net, goal rectangles or None)]. All stubs or nothing."""
    WHY.clear()
    options = [(sx, sy, o) for _, sx, sy, ro in spread(sites(x, y, master, reach, gap), 400) if (sx, sy) != avoid for o in ORI[ro]]
    for radius in (6000, 13000):
        used = 0
        for sx, sy, o in options:
            if clash(master, sx, sy, o):  # met1 inside the cell against wires above it
                continue
            mark, blocked = len(journal), sum(v for k, v in WHY.items() if k[0] == "pin blocked")
            add_inst(inst, master, sx, sy, o)
            for pin, net, _ in links:
                link(inst, pin, net)
            if all(True if goal == "bare" else far(net, inst, pin, 8000 if radius == 6000 else 20000) if goal == "far" else
                   route(net, pin_rects(inst, pin), None, radius, under(net, *goal)) is not None if goal and type(goal[0]) is str else
                   route(net, pin_rects(inst, pin), goal, radius) is not None if goal else connect(net, inst, pin, radius)
                   for pin, net, goal in links) and (
                    later is None or open_pin(pin_rects(inst, later))):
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
        if links and radius == 6000 and all(g and type(g[0]) is not str for _, _, g in links):
            break  # pin-to-pin windows do not grow with the radius
    return False


def resize(inst, master, tag, gap=0):
    """Replace a cell by a stronger variant next to it; every pin gets a new stub."""
    pins = dict(conn[inst])
    rects = {p: pin_rects(inst, p) for p in pins if macros[insts[inst][0]]["pins"].get(p)}
    if set(rects) != {p for p in pins if p[0] != "V"} or not all(macros[master]["pins"].get(p) for p in rects):
        return "resize: pin without li1"
    pins = {p: pins[p] for p in rects}
    for p, n in pins.items():
        detach(n, rects[p])
    x, y = centre([r for R in rects.values() for r in R])
    here = insts[inst][1:3]
    del_inst(inst)
    edits.append(("DEL", inst))
    touched.update(pins.values())
    if not put(inst, master, x, y, [(p, n, None) for p, n in pins.items()], gap=gap, avoid=here if gap else None):
        return f"resize: no site {dict(WHY)}"
    return ""


OUTPUTS = {"X", "Y", "Q", "Q_N", "HI", "LO", "COUT", "SUM", "COUT_N"}


def at_sram(net, part):
    """Does this part of a net end on an SRAM pin? (Wires never cross an SRAM below met5.)"""
    return any(l < 4 and x <= C and X >= a and y <= D and Y >= b for k in part if k in elems[net]
               for l, x, y, X, Y in metal(elems[net][k]) for a, b, C, D in srams)


def places(net, least):
    """Where the wires of a net can be cut: (element, x, y)."""
    out = []
    for k, e in elems[net].items():
        size = e[4]-e[2]+e[5]-e[3] if e[0] == "seg" else 0
        if size < least or e[1] > 3:
            continue
        for f in {size//2} if size < 3400 else {1500, size//2, size-1500} if size < 20000 else range(1500, size-1400, max(4000, size//12)):
            out.append((k, *((e[2]+f//5*5, e[3]) if e[4] > e[2] else (e[2], e[3]+f//5*5))))
    return out


def halve(net, key, x, y):
    """Take a gap out of a wire at (x, y), unless a via or another wire of the net sits there."""
    e = elems[net][key]
    l, gx, gy = e[1], (HW[e[1]]*2+SP[e[1]]+40 if e[4] > e[2] else 0), (HW[e[1]]*2+SP[e[1]]+40 if e[5] > e[3] else 0)
    gx, gy = -(-gx//10)*5, -(-gy//10)*5
    if any(q != key and l in layers_of(g) and any(
            x-gx-300 <= a <= x+gx+300 and y-gy-300 <= b <= y+gy+300 for a, b in ((g[2], g[3]), (g[4], g[5]) if g[0] == "seg" else (g[2], g[3])))
            for q, g in elems[net].items()):
        return False
    del_elem(net, key)
    add_elem(net, wire(l, e[2], e[3], x-gx, y-gy, e[7], ""))
    add_elem(net, wire(l, x+gx, y+gy, e[4], e[5], "", e[8]))
    return True


def branch(inst, pin, master, tag):
    """Cut the wire that serves one load alone and put a cell there; the pin keeps its contact and gets a new net."""
    net, new = conn[inst][pin], tag+"_n"
    px, py = centre(pin_rects(inst, pin))
    tries = 0
    for key, x, y in sorted(places(net, 1500), key=lambda c: abs(c[1]-px)+abs(c[2]-py))[:80]:
        mark, e0, t0 = len(journal), len(edits), set(touched)
        if not halve(net, key, x, y):
            continue
        parts = pieces(net)
        side = next((p for p in parts if (inst, pin) in p), [])
        others = [q for q in side if type(q) is not int and q != (inst, pin) and (q[0] not in insts or "diode" not in insts[q[0]][0])]
        if len(parts) != 2 or others or at_sram(net, side) or any(elems[net][q][0] == "port" for q in side if type(q) is int):
            undo(mark)
            continue
        edits.append(("NET", new))
        for q in side:
            if type(q) is int:
                g = elems[net][q]
                del_elem(net, q)
                add_elem(new, g)
            else:
                link(*q, new)
                edits.append(("CONN", *q, new))
        touched.update((net, new))
        if put(tag, master, x, y, [("A", net, None), ("X", new, None)], tries=12):
            return ""
        undo(mark)
        del edits[e0:]
        touched.clear()
        touched.update(t0)
        tries += 1
    return f"branch: no site after {tries} cuts {dict(WHY)}"


def repeat(net, master, where, tag):
    """Cut a wire of the net and put a buffer there. The driver side becomes a new net.

    where: "near" cuts close to the driver (weak driver), "half" in the middle of the wire length (long wire), "only" like near
    but without falling back to "half" (delay cells).
    """
    driver = [q for q in netpins[net] if q[1] in OUTPUTS]
    if len(driver) != 1 or any(q[0] == "PIN" for q in netpins[net]) and where == "half":
        return "repeat: driver"
    dx, dy = centre(pin_rects(*driver[0]) or [insts[driver[0][0]][1:3]*2])
    total = sum(e[4]-e[2]+e[5]-e[3] for e in elems[net].values() if e[0] == "seg")
    cuts = sorted((abs(x-dx)+abs(y-dy), k, x, y) for k, x, y in places(net, 1500 if where == "only" else 3400))
    if where == "half":
        middle = max((c[0] for c in cuts), default=0)/2
        cuts.sort(key=lambda c: abs(c[0]-middle))
    new, tries = tag+"_n", 0
    for _, key, x, y in cuts[:200 if where == "half" else 60]:
        mark, e0, t0 = len(journal), len(edits), set(touched)
        if not halve(net, key, x, y):
            continue
        parts = pieces(net)
        side = next((p for p in parts if driver[0] in p), None)
        if len(parts) != 2 or not side or at_sram(net, side) or not any(  # a cut that leaves no load behind it drives nothing
                at_sram(net, part) or any(q in netpins[net] and q[1] not in OUTPUTS and q[0] in insts and "diode" not in insts[q[0]][0]
                                          for q in part) for part in parts if part is not side):
            undo(mark)
            continue
        length = sum(elems[net][q][4]-elems[net][q][2]+elems[net][q][5]-elems[net][q][3]
                     for q in side if q in elems[net] and elems[net][q][0] == "seg")
        if where != "only" and length > total*(.35 if where == "near" else .75) or where == "half" and length < total*.25:
            undo(mark)
            continue
        edits.append(("NET", new))
        for q in side:
            if q in elems[net]:
                g = elems[net][q]
                del_elem(net, q)
                add_elem(new, g)
            else:
                link(*q, new)
                edits.append(("CONN", *q, new))
        touched.update((net, new))
        if put(tag, master, x, y, [("A", new, None), ("X", net, None)], tries=12):
            return ""
        undo(mark)
        del edits[e0:]
        touched.clear()
        touched.update(t0)
        tries += 1
        if tries > (30 if where == "half" else 12):
            break
    if where == "near":
        return repeat(net, master, "half", tag)
    return f"repeat: no site after {tries} cuts {dict(WHY)}"


def chain(inst, pin, master, count, tag):
    """count delay cells between a net and one load pin."""
    n, r = conn[inst][pin], pin_rects(inst, pin)
    if not detach(n, r):
        return "pin contact not found"
    link(inst, pin, None)
    touched.add(n)
    src, goal = n, None
    for k in range(count):
        cell, out = f"{tag}_{k}", f"{tag}_n{k}"
        edits.append(("NET", out))
        if k == count-1:
            link(inst, pin, out)
        links = [("A", src, goal)] + ([("X", out, r)] if k == count-1 else [])
        if not put(cell, master, *centre(goal or r), links, reach=60000, later=None if k == count-1 else "X"):
            return f"no site for delay {k} {dict(WHY)}"
        edits.append(("CONN", cell, "X", out))
        link(cell, "X", out)
        src, goal = out, pin_rects(cell, "X")
    edits.append(("CONN", inst, pin, src))
    return ""


def do(op, tag):
    kind, inst = op[:2]
    if kind == "swap" and {p for p in conn[inst] if p[0] != "V"} != {"A", "X"}:
        return resize(inst, op[2], tag)  # only a buffer may be replaced by its A and X pins alone
    if kind == "swap":
        mark, e0, t0 = len(journal), len(edits), set(touched)
        a, b = conn[inst]["A"], conn[inst]["X"]
        ra, rb = pin_rects(inst, "A"), pin_rects(inst, "X")
        if not detach(a, ra) or not detach(b, rb):
            return "pin contact not found"
        x, y = centre(ra+rb)
        del_inst(inst)
        edits.append(("DEL", inst))
        touched.update((a, b))
        if not put(tag, op[2], x, y, [("A", a, None), ("X", b, None)]):
            undo(mark)
            del edits[e0:]
            touched.clear()
            touched.update(t0)
            return "no site" if "clkbuf" in inst else repeat(b, op[2], "near", tag)
        return ""
    if kind == "any":
        for j, o in enumerate(op[2]):
            mark, e0, t0 = len(journal), len(edits), set(touched)
            try:
                why = do(o, f"{tag}_{j}") or loose(mark)
            except KeyError as x:
                why = f"missing {x}"
            if not why:
                return ""
            undo(mark)
            del edits[e0:]
            touched.clear()
            touched.update(t0)
        return why
    if kind == "net":
        edits.append(("NET", inst))
        return ""
    if kind == "cell":  # new cell with its connections
        if not put(inst, op[2], op[3], op[4], [(p, n, None if how == "near" else how) for p, n, how in op[6]], reach=op[5]):
            return f"no site {dict(WHY)}"
        return ""
    if kind == "trunk":  # long straight wire at the first free position; room for a via pad next to it
        net, choices, a, b = inst, *op[2:]
        for l, lo, hi in choices:
            w, d = HW[l]+SP[l]+30, l % 2
            box = (lo-w, a-w, hi+w, b+w) if d else (a-w, lo-w, b+w, hi+w)
            taken = {(s[3-d]-w, s[5-d]+w) for i in range(box[0]//TILE, box[2]//TILE+1) for j in range(box[1]//TILE, box[3]//TILE+1)
                     for s in bins.get((i, j), ()) if s[1] == l and s[0] != net and s[2] < box[2] and s[4] > box[0] and s[3] < box[3] and s[5] > box[1]}
            for t in sorted({lo, *((v+4)//5*5 for _, v in taken if lo <= v <= hi)}):
                if not any(u < t < v for u, v in taken):
                    add_elem(net, wire(l, *((t, a, t, b) if d else (a, t, b, t))))
                    touched.add(net)
                    return ""
        return "trunk: no free track"
    if kind == "join":
        why = join(inst, op[2])
        if why:  # once more with room to go around
            a, b, c, d = op[2]
            why = join(inst, (max(a-10000, DIE[0]), max(b-10000, DIE[1]), min(c+10000, DIE[2]), min(d+10000, DIE[3])), 1)
        return why
    if kind == "repeat":
        src, count = inst, op[5] if len(op) > 5 else 1
        for k in range(count):  # a chain is cut into the wire one cell after the other; keep what fits
            cell = tag if count == 1 else f"{tag}_{k}"
            why = repeat(next(n for p, n in conn[src].items() if p in OUTPUTS), op[3], op[4], cell)
            if why and not k and op[4] == "only":  # no room in the wire: at the load pin, then at the pad side
                n = next(n for p, n in conn[inst].items() if p in OUTPUTS)
                loads = [q for q in netpins[n] if q[1] not in OUTPUTS and "diode" not in insts[q[0]][0]]
                for q in ([*loads] if len(loads) == 1 else [])+[(inst, "A")]:
                    mark, e0, t0 = len(journal), len(edits), set(touched)
                    why = do(["delay", *q, op[3], count], tag)
                    if not why:
                        return ""
                    undo(mark)
                    del edits[e0:]
                    touched.clear()
                    touched.update(t0)
            if why:
                return why if not k else ""
            src = cell
        return ""
    if kind == "resize":
        return resize(inst, op[2], tag)
    if kind == "move":  # same cell, another site with free space on both sides (the native router found no pin access)
        return resize(inst, insts[inst][0], tag, 920)
    if kind == "remove":  # a cell whose output reaches no load: take out the cell, its output net and its input stub
        n, x = next((n, p) for p, n in conn[inst].items() if p in OUTPUTS)
        if any(q != (inst, x) and "diode" not in insts[q[0]][0] for q in netpins[n] if q[0] in insts) or ("PIN", n) in netpins[n]:
            return "remove: has a load"
        diodes = [q[0] for q in netpins[n] if q[0] != inst]
        for p, m in list(conn[inst].items()):
            if p != x:
                detach(m, pin_rects(inst, p))
                touched.add(m)
        for k in list(elems[n]):
            del_elem(n, k)
        for c in [inst, *diodes]:
            del_inst(c)
            edits.append(("DEL", c))
        edits.append(("DELNET", n))
        touched.discard(n)
        return ""
    if kind == "insert":
        pin, master = op[2:]
        mark0 = len(journal)
        n, r = conn[inst][pin], pin_rects(inst, pin)
        if not detach(n, r):
            return "pin contact not found"
        big = re.sub(r"_[12]$", "_4", insts[inst][0])
        mark, e0, t0 = len(journal), len(edits), set(touched)
        new = tag+"_n"
        edits.extend([("NET", new), ("CONN", inst, pin, new)])
        link(inst, pin, new)
        touched.add(n)
        if not put(tag, master, *centre(r), [("A", new, r), ("X", n, None)]):
            why = f"no site {dict(WHY)}"
            undo(mark)
            del edits[e0:]
            touched.clear()
            touched.update(t0)
            if big in macros and big != insts[inst][0] and "dly" not in master:
                why = resize(inst, big, tag)
            if why:
                undo(mark0)
                del edits[e0:]
                touched.clear()
                touched.update(t0)
                why = repeat(n, master, "near", tag)
            return why
        return ""
    if kind == "delay":
        for count in range(op[4], 0, -1):  # fewer cells rather than none; the next round adds the rest
            mark, e0, t0 = len(journal), len(edits), set(touched)
            why = chain(inst, op[2], op[3], count, tag)
            if not why:
                return ""
            undo(mark)
            del edits[e0:]
            touched.clear()
            touched.update(t0)
        n = conn[inst][op[2]]  # the pin is walled in: cut the wire instead, if nothing else hangs on it
        if len([q for q in netpins[n] if q[1] not in OUTPUTS and q[0] in insts and "diode" not in insts[q[0]][0]]) == 1:
            why = repeat(n, op[3], "only", tag)
        return branch(inst, op[2], op[3], tag) if why else ""
    return "skipped"


ROW0 = min(row_at)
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
        for ry in range((y-2720-ROW0)//2720*2720+ROW0, y+1, 2720):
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


def loose(mark):
    """Trim the nets changed since mark. Names one that is left in two pieces."""
    for n in {j[1] for j in journal[mark:] if j[0] in (put_elem, drop_elem)}:
        tidy(n)
        if len(pieces(n)) > 1:
            return f"open net {n}"
    return ""


def attempt(k, op):
    """Run one edit. Returns (reason, record); the record holds the element and cell changes for replay in the parent."""
    e0, t1 = len(edits), set(touched)
    journal.clear()
    try:
        why = do(op, f"{run.name[4:]}_{op[0][0]}{k}")
    except KeyError as x:
        why = f"missing {x}"
    if not why:
        for n in {j[1] for j in journal if j[0] in (put_elem, drop_elem)}:
            tidy(n)
            if op[0] not in ("cell", "trunk", "join") and len(pieces(n)) > 1:
                why = f"open net {n}"
    if why:
        undo(0)
        del edits[e0:]
        touched.clear()
        touched.update(t1)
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
            link(*e[1:])
    edits.extend(rec["edits"])
    return True


nets_of = {}


ops = json.load(open(run / "ops.json"))
if not ops:  # audit: every routed net of the layout must be one piece
    split = [n for n in elems if len(pieces(n)) > 1]
    print("AUDIT nets", len(elems), "split", len(split), split[:20], round(time.time()-t0), "s")
    sys.exit(bool(split))
report = [op+["not run"] for op in ops]
WORKERS, EDGE = 6, 60000  # EDGE/2: how far stubs and via pads reach beyond the wire they connect to
where = {k: insts[op[1]][1] for k, op in enumerate(ops) if op[1] in insts and op[0] not in ("cell", "net", "trunk", "join")}
order = sorted(where, key=where.get)
cutsx = [where[order[len(order)*w//WORKERS]] for w in range(1, WORKERS)] if len(order) > 40 else []
zone = {}
for k in where if cutsx else ():  # an edit may put its cell anywhere along the output nets, so these decide the strip
    xs = [where[k]] + [x for p, n in conn[ops[k][1]].items() if p in OUTPUTS for e in elems.get(n, {}).values() for x in (e[2], e[4] if e[0] == "seg" else e[2])]
    if bisect.bisect(cutsx, min(xs)-EDGE//2) == bisect.bisect(cutsx, max(xs)+EDGE//2):
        zone[k] = bisect.bisect(cutsx, xs[0])
if zone:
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
    for n in sorted((touched | {e[1] for e in edits if e[0] == "NET"}) - {e[1] for e in edits if e[0] == "DELNET"}):
        print("    -", n, file=f)
        for e in elems[n].values():
            if e[0] != "port":
                print("     ", raw_of(e), file=f)
bad = [r for r in report if r[-1]]
# "join" is content with one part in its box: a net that is still in two pieces shows up only here
broken = sorted(n for n in touched if n in elems and len(pieces(n)) > 1)
print("done", len(ops), "failed", len(bad), "open nets", len(broken), broken[:20], round(time.time()-t0), "s", bad[:40])
