"""Connect new antenna diodes to their already routed nets with short met1..met4 stubs. No existing wire is removed.

hook_c4j.py <run dir with edit.def, after, diodes.tsv> <standard-cell LEF>
hook_c4j.py <run dir with edit.def, after> <standard-cell LEF> <antenna.rpt>
The second form picks its own diode sites: free row sites near the violating gate's net, on the part that is already
connected to the gate when the violating layer is made, tried nearest first until a stub fits. It writes diodes.tsv.
Writes patch.def and names for chain_import.tcl, and failed.txt. Units: DEF database units (1 nm).
"""
from collections import defaultdict
import bisect
import heapq
import re
import sys
from pathlib import Path

run = Path(sys.argv[1])
LAYERS = ("met1", "met2", "met3", "met4")
SP = (140, 140, 300, 300)
HW = (70, 70, 150, 150)
VIAS = ("M1M2_PR", "M2M3_PR", "M3M4_PR")  # between layer k and k+1
CUT = {"L1M1": 360, "M1M2": 320, "M2M3": 400, "M3M4": 400}  # centre distance, cut plus spacing
AREA = (83000, 67600, 240000, 240000)
TILE = 10000
STEP = 85
via_box = defaultdict(dict)
for line in open("eco/def.log"):
    p = line.split()
    if len(p) == 6:
        via_box[p[0]][p[1]] = tuple(map(int, p[2:]))
PG_VIA = {"met1": (1440, 240), "met2": (1410, 185), "met3": (1500, 270), "met4": (1500, 240)}

diodes, wanted = [], []
if len(sys.argv) > 3:
    for line in open(sys.argv[3]):
        p = line.split()
        if line.startswith("Net:"): net = p[1]
        elif p and p[0] == "Pin:": pin = p[1]
        elif p and p[0] == "Layer:": layer = p[1]
        elif "VIOLATED" in line and (net, pin, layer) not in wanted: wanted.append((net, pin, layer))
for line in open(run / "diodes.tsv") if not wanted else ():
    p = line.rstrip("\n").split("\t")
    x, y = map(int, p[2].split())
    diodes.append((p[0], x, y, next(q for q in p[3:] if q.startswith("DIODE="))[6:]))
names = {d[3] for d in diodes} | {w[0] for w in wanted}
active = {(i, j) for _, x, y, _ in diodes for i in range((x-20000)//TILE, (x+20000)//TILE+1)
          for j in range((y-20000)//TILE, (y+20000)//TILE+1)}
if wanted:  # every tile near a wire of the violating nets
    net = None
    live = False
    for line in open(run / "edit.def"):
        if line.startswith("NETS "): live = True
        if not live: continue
        if line.startswith("    - "): net = line.split()[1]
        if net not in names or "(" not in line or line.startswith("    - "): continue
        q = line[line.index("("):].replace("(", " ").replace(")", " ").split()
        if not re.fullmatch(r"-?\d+", q[0]): continue
        x, y = int(q[0]), int(q[1])
        X, Y = (x, y) if len(q) < 4 or q[2] in ("RECT",) or not re.fullmatch(r"\*|\d+", q[2]) else (x if q[2] == "*" else int(q[2]), y if q[3] == "*" else int(q[3]))
        active |= {(i, j) for i in range((min(x, X)-20000)//TILE, (max(x, X)+20000)//TILE+1)
                   for j in range((min(y, Y)-20000)//TILE, (max(y, Y)+20000)//TILE+1)}
bins = defaultdict(list)


def add(net, layer, x, y, X, Y):
    for i in range(x//TILE, X//TILE+1):
        for j in range(y//TILE, Y//TILE+1):
            if (i, j) in active:
                bins[i, j].append((net, layer, x, y, X, Y))


# cell metal
macros, name, layer, size = {}, None, None, None
for line in open(sys.argv[2]):
    p = line.split()
    if not p: continue
    if p[0] == "MACRO": name, layer = p[1], None; macros[name] = [None, []]
    elif p[0] == "SIZE" and name: macros[name][0] = (round(float(p[1])*1000), round(float(p[3])*1000))
    elif p[0] == "LAYER": layer = p[1]
    elif p[0] == "RECT" and layer in LAYERS:
        macros[name][1].append((layer, *(round(float(v)*1000) for v in p[1:5])))
orient_of, where, busy = {}, {}, defaultdict(list)
for line in open(run / "after"):
    m = re.match(r"(.*) (\S+) \{(-?\d+) (-?\d+)\} (\S+)$", line)
    if not m: continue
    inst, master, x, y, o = m[1], m[2], int(m[3]), int(m[4]), m[5]
    if inst.startswith("ANTENNA_"): orient_of[inst] = o
    if master.startswith("sky130_sram"):
        for l in LAYERS: add("SRAM", l, x, y, x+683100, y+416540)
        continue
    where[inst] = (x, y, x+macros[master][0][0], y+macros[master][0][1])
    busy[y].append((x, x+macros[master][0][0]))
    if (x//TILE, y//TILE) not in active: continue
    (w, h), rects = macros[master]
    for l, a, b, c, d in rects:
        if o in ("MY", "R180"): a, c = w-c, w-a
        if o in ("MX", "R180"): b, d = h-d, h-b
        add("CELL", l, x+a, y+b, x+c, y+d)

lines, segs = defaultdict(list), defaultdict(list)
cuts = defaultdict(list)
section = net = None
rows = []
for line in open(run / "edit.def"):
    if line.startswith("ROW "): p = line.split(); rows.append((int(p[4]), int(p[3]), int(p[7]), p[5]))
    if line.startswith(("SPECIALNETS ", "NETS ")): section = line.split()[0]; continue
    if line.startswith("END "): section = None; continue
    if not section: continue
    if line.startswith("    - "): net = line.split()[1]
    if section == "NETS" and net in names: lines[net].append(line)
    if "ROUTED " not in line and "NEW " not in line: continue
    p = line.replace("+ ROUTED", "NEW").split()
    layer = p[1]
    k = p.index("(")
    e = p.index(")", k)
    x, y = int(p[k+1]), int(p[k+2])
    rest = p[e+1:]
    if section == "SPECIALNETS":
        if rest and rest[0] == "(":
            if layer not in LAYERS: continue
            X = x if rest[1] == "*" else int(rest[1]); Y = y if rest[2] == "*" else int(rest[2])
            w = int(p[2])//2
            if not w: continue
            if x == X: add("PG", layer, x-w, min(y, Y), x+w, max(y, Y))
            else: add("PG", layer, min(x, X), y-w, max(x, X), y+w)
        elif (x//TILE, y//TILE) in active:
            for l, (a, b) in PG_VIA.items(): add("PG", l, x-a, y-b, x+a, y+b)
        continue
    if rest and rest[0] == "(":
        if layer not in LAYERS: continue
        X = x if rest[1] == "*" else int(rest[1]); Y = y if rest[2] == "*" else int(rest[2])
        x, X, y, Y = min(x, X), max(x, X), min(y, Y), max(y, Y)
        w = HW[LAYERS.index(layer)]
        add(net, layer, x-w, y-w, X+w, Y+w)
        if net in names: segs[net].append((layer, x, y, X, Y, len(lines[net])-1))
    elif rest and rest[0] == "RECT":
        if layer in LAYERS: a = list(map(int, rest[2:6])); add(net, layer, x+a[0], y+a[1], x+a[2], y+a[3])
    elif rest:
        for l in LAYERS:
            if l in via_box[rest[0]]:
                a = via_box[rest[0]][l]; add(net, l, x+a[0], y+a[1], x+a[2], y+a[3])
        if net in names and rest[0][:4] in CUT: cuts[net].append((rest[0][:4], x, y))
print("diodes", len(diodes), "nets", len(names), flush=True)



def pad(via, l):
    a, b, c, d = via_box[via][LAYERS[l]]
    return max(-a, c), max(-b, d)


BOX = {"wire": {l: (HW[l], HW[l]) for l in range(4)}, "L1M1": {0: pad("L1M1_PR_MR", 0)},
       **{v[:4]: {k: pad(v, k), k+1: pad(v, k+1)} for k, v in enumerate(VIAS)}}


def metal(shape):
    """(layer index, rectangle) of one stub shape."""
    if shape[0] == "wire":
        l = LAYERS.index(shape[1]); w = HW[l]
        return [(l, (shape[2]-w, shape[3]-w, shape[4]+w, shape[5]+w))]
    _, _, x, y, v = shape
    return [(l, (x+a[0], y+a[1], x+a[2], y+a[3])) for l, n in enumerate(LAYERS) if n in via_box[v] for a in [via_box[v][n]]]


def conflicts(shapes, own):
    """Same-net spacing, cut spacing and minimum area of a proposed stub. Returns offending (layer, rectangle)."""
    new = [m for s in shapes for m in metal(s)]
    cover = defaultdict(list)
    for l, r in new: cover[l].append(r)
    for r in own: cover[LAYERS.index(r[1])].append(r[2:])
    bad = []
    for l, a in new:
        for b in cover[l]:
            gx, gy = max(a[0]-b[2], b[0]-a[2], 0), max(a[1]-b[3], b[1]-a[3], 0)
            if not (gx or gy) or gx*gx+gy*gy >= SP[l]**2: continue
            X = sorted((max(a[0], b[0]), min(a[2], b[2]))); Y = sorted((max(a[1], b[1]), min(a[3], b[3])))
            # sample close to the edges too: a pad 15 nm wider than its wire leaves slivers that count
            pts = [(X[0]+dx, Y[0]+dy) for dx in {2, (X[1]-X[0])//2, X[1]-X[0]-2} for dy in {2, (Y[1]-Y[0])//4, (Y[1]-Y[0])//2, 3*(Y[1]-Y[0])//4, Y[1]-Y[0]-2}]
            pts += [(X[0]+dx, Y[0]+dy) for dx in {(X[1]-X[0])//4, 3*(X[1]-X[0])//4} for dy in {2, Y[1]-Y[0]-2}]
            if not all(any(c[0] <= x <= c[2] and c[1] <= y <= c[3] for c in cover[l]) for x, y in pts): bad.append((l, a))
    meet = lambda r, o: r[0] <= o[2] and r[2] >= o[0] and r[1] <= o[3] and r[3] >= o[1]
    for l in {l for l, _ in new}:
        left = [r for k, r in new if k == l]
        old = [o[2:] for o in own if o[1] == LAYERS[l]]
        while left:
            part, grow = [left.pop()], True
            while grow:
                grow = [r for r in left if any(meet(r, q) for q in part)]
                part += grow; left = [r for r in left if r not in grow]
            if any(meet(r, o) for r in part for o in old): continue
            wide = (max(r[2] for r in part)-min(r[0] for r in part))*min(r[3]-r[1] for r in part)
            tall = (max(r[3] for r in part)-min(r[1] for r in part))*min(r[2]-r[0] for r in part)
            if max(wide, tall) < AREA[l]: bad += [(l, r) for r in part]
    vias = [s for s in shapes if s[0] == "via"]
    for i, u in enumerate(vias):
        for v in vias[:i]:
            if u[4] == v[4] and max(abs(u[2]-v[2]), abs(u[3]-v[3])) < CUT[u[4][:4]]: bad += metal(u)
    return bad


SPAN = {"L1M1": (0,), "M1M2": (0, 1), "M2M3": (1, 2), "M3M4": (2, 3)}


def route(inst, x, y, net, radius, only=None, top=3):
    o = orient_of[inst]
    px, py = x+460, (y+255, y+2465) if o in ("R0", "MY") else (y+255, y+2465)
    x0, x1, y0, y1 = px-radius, px+radius, y+1360-radius, y+1360+radius
    box = [r for i in range((x0-3000)//TILE, (x1+3000)//TILE+1) for j in range((y0-3000)//TILE, (y1+3000)//TILE+1)
           for r in bins.get((i, j), ()) if r[2] < x1+500 and r[4] > x0-500 and r[3] < y1+500 and r[5] > y0-500]
    near, own = {r for r in box if r[0] != net}, {r for r in box if r[0] == net}
    mine = [s for s in segs[net] if (only is None or s in only[0]) and s[1] <= x1 and s[3] >= x0 and s[2] <= y1 and s[4] >= y0]
    spots = [c for c in cuts[net] if (only is None or c in only[1]) and x0 <= c[1] <= x1 and y0 <= c[2] <= y1]
    if not mine and not spots: return None
    xs = sorted({*range(x0//STEP*STEP, x1, STEP), px, *(v for s in mine for v in (s[1], s[3]) if x0 <= v <= x1), *(c[1] for c in spots)})
    ys = sorted({*range(y0//STEP*STEP, y1, STEP), *(v for s in mine for v in (s[2], s[4]) if y0 <= v <= y1), *(c[2] for c in spots)})
    bad = {}

    def cells(r, hx, hy, sp):
        i0, i1 = bisect.bisect_right(xs, r[0]-hx-sp), bisect.bisect_left(xs, r[2]+hx+sp)
        j0, j1 = bisect.bisect_right(ys, r[1]-hy-sp), bisect.bisect_left(ys, r[3]+hy+sp)
        return ((i, j) for i in range(i0, i1) for j in range(j0, j1))
    for kind, boxes in BOX.items():
        for l, (hx, hy) in boxes.items():
            t = bad[kind, l] = set()
            for r in near:
                if r[1] == LAYERS[l]: t.update(cells(r[2:], hx, hy, SP[l]))
    near_cuts = [c for c in cuts[net] if abs(c[1]-px) < radius+500 and abs(c[2]-y) < radius+3500]

    def cut_ok(kind, i, j):
        return all(max(abs(c[1]-xs[i]), abs(c[2]-ys[j])) >= CUT[kind]
                   for c in near_cuts if c[0] == kind)
    goal = {}
    for s in mine:
        l = LAYERS.index(s[0])
        if s[1] == s[3]:
            i = bisect.bisect_left(xs, s[1])
            if i < len(xs) and xs[i] == s[1]:
                for j in range(bisect.bisect_left(ys, s[2]), bisect.bisect_right(ys, s[4])): goal.setdefault((l, i, j), s)
        else:
            j = bisect.bisect_left(ys, s[2])
            if j < len(ys) and ys[j] == s[2]:
                for i in range(bisect.bisect_left(xs, s[1]), bisect.bisect_right(xs, s[3])): goal.setdefault((l, i, j), s)
    for c in spots:
        for l in SPAN[c[0]]: goal.setdefault((l, bisect.bisect_left(xs, c[1]), bisect.bisect_left(ys, c[2])), None)
    penalty = defaultdict(int)
    for attempt in range(25):
        q, cost, prev = [], {}, {}
        i = xs.index(px)
        for j, yy in enumerate(ys):
            if py[0]+85 <= yy <= py[1]-85 and (i, j) not in bad["L1M1", 0] and cut_ok("L1M1", i, j):
                u = (0, i, j); cost[u] = abs(yy-y-1360)//20+penalty[u]; prev[u] = None; heapq.heappush(q, (cost[u], u))
        end = None
        while q:
            g, u = heapq.heappop(q)
            if g != cost[u]: continue
            if u in goal: end = u; break
            l, i, j = u
            nxt = []
            for I, J in ((i-1, j), (i+1, j), (i, j-1), (i, j+1)):
                if 0 <= I < len(xs) and 0 <= J < len(ys) and (I, J) not in bad["wire", l]:
                    nxt.append(((l, I, J), abs(xs[I]-xs[i])+abs(ys[J]-ys[j])))
            for L, k in ((l+1, l), (l-1, l-1)):
                if 0 <= k < top:
                    v = VIAS[k][:4]
                    if (i, j) not in bad[v, k] and (i, j) not in bad[v, k+1] and cut_ok(v, i, j): nxt.append(((L, i, j), 700))
            for v, c in nxt:
                c += penalty.get(v, 0)
                if g+c < cost.get(v, 1 << 60): cost[v] = g+c; prev[v] = u; heapq.heappush(q, (g+c, v))
        if end is None: return None
        path = [end]
        while prev[path[-1]]: path.append(prev[path[-1]])
        path.reverse()
        pts = [(l, xs[i], ys[j]) for l, i, j in path]
        out = [("via", "li1", pts[0][1], pts[0][2], "L1M1_PR_MR")]
        k = 0
        while k < len(pts)-1:
            a, m = pts[k], k+1
            if pts[m][0] != a[0]:
                z = min(a[0], pts[m][0]); out.append(("via", LAYERS[z], a[1], a[2], VIAS[z])); k = m; continue
            ax = 1 if pts[m][1] != a[1] else 2
            while m+1 < len(pts) and pts[m+1][0] == a[0] and pts[m+1][3-ax] == a[3-ax]: m += 1
            b = pts[m]
            out.append(("wire", LAYERS[a[0]], min(a[1], b[1]), min(a[2], b[2]), max(a[1], b[1]), max(a[2], b[2]))); k = m
        wrong = conflicts(out, own)
        if not wrong: return out, goal[end], pts[-1], cost[end]
        for l, r in wrong:
            for i, j in cells(r, 0, 0, 1): penalty[l, i, j] += 400
    return None


added, failed = defaultdict(list), []


def accept(r, net):
    shapes, target, (l, ex, ey), c = r
    if target and (ex, ey) not in ((target[1], target[2]), (target[3], target[4])):
        # split the target segment so that the junction is a wire vertex
        t = target
        segs[net].remove(t)
        rest = ("wire", t[0], ex, ey, t[3], t[4])
        if t[5] is None:
            added[net].remove(("wire", *t[:5])); added[net] += [("wire", t[0], t[1], t[2], ex, ey), rest]
        elif "ROUTED" in lines[net][t[5]]:
            lines[net][t[5]] = re.sub(r"\(.*", f"( {t[1]} {t[2]} ) ( {ex} {ey} )", lines[net][t[5]].rstrip()) + "\n"; added[net].append(rest)
        else:
            lines[net][t[5]] = None; added[net] += [("wire", t[0], t[1], t[2], ex, ey), rest]
        # the shortened ROUTED line keeps its index only through the untouched half
        segs[net] += [(t[0], t[1], t[2], ex, ey, t[5] if t[5] is not None and lines[net][t[5]] else None), (*rest[1:], None)]
    for s in shapes:
        added[net].append(s)
        if s[0] == "wire":
            _, lay, a, b, A, B = s
            w = HW[LAYERS.index(lay)]; add(net, lay, a-w, b-w, A+w, B+w); segs[net].append((lay, a, b, A, B, None))
        else:
            _, _, a, b, v = s
            cuts[net].append((v[:4], a, b))
            for lay in LAYERS:
                if lay in via_box[v]: z = via_box[v][lay]; add(net, lay, a+z[0], b+z[1], a+z[2], b+z[3])


def island(net, pin, layer):
    """Segments and cuts tied to the gate through metal up to the violating layer."""
    top = LAYERS.index(layer)
    x, y, X, Y = where[pin.rsplit("/", 1)[0]]
    S = [s for s in segs[net] if LAYERS.index(s[0]) <= top]
    C = [c for c in cuts[net] if max(SPAN[c[0]]) <= top]
    todo = [c for c in C if c[0] == "L1M1" and x <= c[1] <= X and y <= c[2] <= Y]
    if not todo:  # the cell pin itself is on met1
        todo = [v for v in S if v[0] == "met1" and v[1] <= X and v[3] >= x and v[2] <= Y and v[4] >= y]
        todo += [c for c in C if c[0] == "M1M2" and x <= c[1] <= X and y <= c[2] <= Y]
    seen = set(todo)
    while todo:
        u = todo.pop()
        ub = (SPAN[u[0]], u[1], u[2], u[1], u[2]) if u[0] in SPAN else ((LAYERS.index(u[0]),), *u[1:5])
        for v in S+C:
            if v in seen: continue
            vb = (SPAN[v[0]], v[1], v[2], v[1], v[2]) if v[0] in SPAN else ((LAYERS.index(v[0]),), *v[1:5])
            if set(ub[0]) & set(vb[0]) and ub[1] <= vb[3] and vb[1] <= ub[3] and ub[2] <= vb[4] and vb[2] <= ub[4]: seen.add(v); todo.append(v)
    return {v for v in seen if v[0] in LAYERS}, {v for v in seen if v[0] in SPAN}


def free(net, l, r):
    return not any(o[0] != net and o[1] == LAYERS[l] and o[2] < r[2]+SP[l] and o[4] > r[0]-SP[l] and o[3] < r[3]+SP[l] and o[5] > r[1]-SP[l]
                   for i in range((r[0]-400)//TILE, (r[2]+400)//TILE+1) for j in range((r[1]-400)//TILE, (r[3]+400)//TILE+1)
                   for o in bins.get((i, j), ()))


def hop(net, island_segs, gate):
    """Replace 600 nm of a long horizontal met1 wire by met2, as close to the gate as it fits."""
    spots = []
    for t in island_segs:
        if t[0] == "met1" and t[2] == t[4] and t[3]-t[1] > 3000:
            spots += [(abs(a-gate[0])+abs(t[2]-gate[1]), a, t) for a in range((t[1]+1000)//5*5, t[3]-1600, 85)]
    for d, a, t in sorted(spots):
        b, y = a+600, t[2]
        shapes = [("via", "met1", a, y, "M1M2_PR"), ("wire", "met2", a, y, b, y), ("via", "met1", b, y, "M1M2_PR")]
        if any(abs(c[1]-z) < 700 and abs(c[2]-y) < 500 for c in cuts[net] for z in (a, b)): continue
        if any(o != t and o[0] in ("met1", "met2") and o[1] <= b+500 and o[3] >= a-500 and o[2] <= y+400 and o[4] >= y-400 for o in segs[net]): continue
        if not all(free(net, l, r) for s in shapes for l, r in metal(s)): continue
        accept((shapes, t, (0, a, y), 0), net)  # splits t at a; now shorten the right half
        right = next(s for s in segs[net] if s[:5] == ("met1", a, y, t[3], y))
        segs[net].remove(right); segs[net].append(("met1", b, y, t[3], y, None))
        added[net].remove(("wire", "met1", a, y, t[3], y)); added[net].append(("wire", "met1", b, y, t[3], y))
        return a, y, "distance", d
    failed.append((net, "no hop"))


wanted += [w for w in wanted if w[2] == "met5"]*2  # a met5 ratio is far over its limit: three diodes at once
for k, (net, pin, layer) in enumerate(wanted):
    if layer == "met5":  # everything is connected by then: any place on the net will do
        only, top = (set(segs[net]), set(cuts[net])), 3
    else:
        only, top = island(net, pin, layer), LAYERS.index(layer)  # a stub through a higher layer does not protect the gate while this layer is made
    x, y, X, Y = where[pin.rsplit("/", 1)[0]]
    if layer == "met1" and not any(c[0] == "L1M1" and x <= c[1] <= X and y <= c[2] <= Y for c in only[1]):
        # the checker does not credit diodes to a gate pin that is itself on met1: cut the met1 run with a met2 hop
        print(net, pin, "hop", hop(net, only[0], ((x+X)//2, (y+Y)//2)), flush=True)
        continue
    pts = {(c[1], c[2]) for c in only[1]} | {(x, y) for s in only[0] for x in range(s[1], s[3]+1, 2000) for y in range(s[2], s[4]+1, 2000)}
    sites = {}
    for ry, rx, n, ro in rows:
        for x, y in pts:
            if not ry-12000 <= y <= ry+14700: continue
            for i in range(max(0, (x-12000-rx)//460), min(n-1, (x+12000-rx)//460)):
                sx = rx+460*i
                if any(a < sx+920 and sx < b for a, b in busy[ry] if a < x+16000 and b > x-16000): continue
                d = abs(sx+460-x)+abs(ry+1360-y)
                if d < sites.get((sx, ry, ro), 1 << 60): sites[sx, ry, ro] = d
    best = None
    for tries, ((sx, ry, ro), d) in enumerate(sorted(sites.items(), key=lambda v: v[1])[:60]):
        inst = f"ANTENNA_H{run.name[4:]}_{k}"
        orient_of[inst] = {"N": "R0", "FS": "MX", "S": "R180", "FN": "MY"}[ro]
        r = route(inst, sx, ry, net, 6000, only, top) or (route(inst, sx, ry, net, 12000, only, top) if tries < 8 else None)
        if r: best = r; break
    print(net, pin, layer, "island", len(only[0]), len(only[1]), "sites", len(sites), "used", tries if best else "NONE", best and best[3], flush=True)
    if not best: failed.append((net, pin, layer)); continue
    accept(best, net); busy[ry].append((sx, sx+920))
    diodes.append((inst, sx, ry, net))
if wanted:
    with open(run / "diodes.tsv", "w") as f:
        for inst, x, y, net in diodes: print(inst, "sky130_fd_sc_hd__diode_2", f"{x} {y}", "DIODE="+net, orient_of[inst], sep="\t", file=f)
for radius in () if wanted else (6000, 12000, 20000):
    todo, failed = (sorted(diodes) if radius == 6000 else failed), []
    for inst, x, y, net in todo:
        r = route(inst, x, y, net, radius)
        if r: accept(r, net); print(inst, net, "cost", r[3])
        else: failed.append((inst, x, y, net))
    print("radius", radius, "left", len(failed), flush=True)

with open(run / "patch.def", "w") as f:
    done = [n for n in lines if added[n]]
    print(f"VERSION 5.8 ;\nDIVIDERCHAR \"/\" ;\nBUSBITCHARS \"[]\" ;\nDESIGN fault_v_h2c_top ;\nUNITS DISTANCE MICRONS 1000 ;\nNETS {len(done)} ;", file=f)
    for n in done:
        kept = lines[n]
        i = next(k for k, line in enumerate(kept) if line and "+ ROUTED" in line) + 1
        # a wire split on the last line of the net keeps its ';'
        if kept[-1] is None: kept[-1] = "      ;\n"
        new = []
        for s in added[n]:
            if s[0] == "via": new.append(f"      NEW {s[1]} ( {s[2]} {s[3]} ) {s[4]}\n")
            elif s[2:4] != s[4:6]: new.append(f"      NEW {s[1]} ( {s[2]} {s[3]} ) ( {s[4]} {s[5]} )\n")
        f.writelines([line for line in kept[:i] if line] + new + [line for line in kept[i:] if line])
    print("END NETS\nEND DESIGN", file=f)
(run / "names").write_text("".join(n + "\n" for n in done))
(run / "failed.txt").write_text("".join(" ".join(map(str, d)) + "\n" for d in failed))
