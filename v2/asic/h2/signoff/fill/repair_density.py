"""Correct a dummy fill that misses the sliding-density limits by a little.

repair_density.py <base GDS> <fill GDS> <sliding_density.json of that fill> <new fill GDS> <report.json>
Layer above its limit: whole dummy islands leave the failing windows, spread evenly. Layer below it: 0.58 and 0.30 um squares go
into the free space of the failing windows, with the keep-outs of the PDK's own two finest passes (0.5 and 0.3 um to circuit
metal, 0.2 um to other fill). Circuit shapes and all other fill layers stay as they are. The density, grid and BEOL checks that
follow decide; this script only prepares the fill.
"""
from pathlib import Path
import collections, hashlib, json, math, sys, pya
import os
TOP = os.environ.get('FV2_TOP') or 'fault_v_asic_top'
basefile, fillfile, density, target, report = map(Path, sys.argv[1:6]); assert not target.exists()
MARGIN, PITCH = .006, 70
# layer: circuit metal, fill, blocks (PDK tech, cifinput)
SPEC = {'LI': ([(67, 20)], [(67, 99), (56, 28)], []),
        'MET1': ([(68, 20)], [(68, 99), (36, 28)], [(68, 10), (68, 98)]),
        'MET2': ([(69, 20)], [(69, 99), (41, 28)], [(69, 10), (69, 98), (105, 52)])}
base = pya.Layout(); fill = pya.Layout(); base.read(str(basefile)); fill.read(str(fillfile))
u = base.dbu; assert u == fill.dbu
bt, ft = base.cell(TOP), fill.top_cell()
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
old = json.loads(density.read_text())
assert old['base_sha256'] == sha(basefile) and old['fill_sha256'] == sha(fillfile), 'density report of another fill'
W, H = old['die_um']


def region(layout, cell, spec, box):
    r = pya.Region()
    for a, b in spec:
        i = layout.find_layer(a, b)
        if i is not None:
            r += pya.Region(cell.begin_shapes_rec_overlapping(i, box))
    r.merge()
    return r


def box(x, y, w=PITCH, h=PITCH):
    return pya.Box(round(x/u), round(y/u), round(min(x+w, W)/u), round(min(y+h, H)/u))


def islands(spec):
    r = pya.Region()
    for a, b in spec:
        i = fill.find_layer(a, b)
        if i is not None:
            r += pya.Region(ft.begin_shapes_rec(i))
    r.merge()
    return r


def squares(free, side, gap):
    """Squares of `side` inside `free`, `gap` apart, a row grid of its own for every free polygon."""
    out = pya.Region()
    s, p = round(side/u), round((side+gap)/u)
    for poly in free.sized(-(s//2)).sized(s//2).merged().each():  # opening: only places that take a square
        spots = pya.Region(poly).sized(-(s//2)).merged()  # legal centres
        b = spots.bbox()
        for y in range(b.bottom, b.top+1, p):
            for x in range(b.left, b.right+1, p):
                c = pya.Box(x-s//2, y-s//2, x+s//2, y+s//2)
                if (pya.Region(c)-pya.Region(poly)).is_empty():
                    out.insert(c)
    return out


def apart(boxes, gap):
    """Only those at least `gap` from every one kept before: squares() places each free polygon on its own, and two can be neighbours."""
    g, cell, grid, out = round(gap/u), round(2/u), collections.defaultdict(list), pya.Region()
    for a in (p.bbox() for p in boxes.each()):
        near = [(i, j) for i in range((a.left-g)//cell, (a.right+g)//cell+1) for j in range((a.bottom-g)//cell, (a.top+g)//cell+1)]
        if any(max(0, b.left-a.right, a.left-b.right)**2+max(0, b.bottom-a.top, a.bottom-b.top)**2 < g*g for k in near for b in grid[k]):
            continue
        for k in near:
            grid[k].append(a)
        out.insert(a)
    return out


result = {}
for name, layer in old['layers'].items():
    lo, hi = layer['limits']
    bad = [w for w in layer['windows'] if w['pass'] is False]
    if not bad:
        continue
    circuit, dummy, block = SPEC[name]
    high = [w for w in bad if w['density'] > hi]
    low = [w for w in bad if w['density'] < lo]
    assert not (high and low), name
    tiles = sorted({(w['x_um']+i*PITCH, w['y_um']+j*PITCH) for w in bad for i in range(10) for j in range(10) if w['x_um']+i*PITCH < W and w['y_um']+j*PITCH < H})
    have = islands(dummy)
    size = lambda w: (min(w['x_um']+700, W)-w['x_um'])*(min(w['y_um']+700, H)-w['y_um'])
    if high:
        inside = {t: pya.Region() for t in tiles}
        for p in have.each():
            c = p.bbox().center()
            t = (int(c.x*u//PITCH)*PITCH, int(c.y*u//PITCH)*PITCH)
            if t in inside:
                inside[t].insert(p)
        amount = {t: r.area()*u*u for t, r in inside.items()}
        share = max((w['density']-hi+MARGIN)*size(w)/sum(amount.get((w['x_um']+i*PITCH, w['y_um']+j*PITCH), 0) for i in range(10) for j in range(10)) for w in high)
        assert share < .9, (name, share)
        change = pya.Region(); debt = 0.
        for t in tiles:  # row by row, every 1/share-th island
            for p in sorted(inside[t].each(), key=lambda p: (p.bbox().bottom, p.bbox().left)):
                debt += share
                if debt >= 1:
                    debt -= 1
                    change.insert(p)
        new = have-change
        assert ((new | change) ^ have).is_empty()
        what = 'removed'
    else:
        want = max((lo+MARGIN-w['density'])*size(w) for w in low)/100  # um2 per tile if every tile of the window helps alike
        change = pya.Region()
        room = {}
        for t in tiles:
            b = box(*t); wide = b.enlarged(round(3/u))
            metal = region(base, bt, circuit+block, wide)
            other = region(fill, ft, dummy, wide)
            inner = pya.Region(b.enlarged(-round(.1/u)))  # half the gap to the next tile
            first = squares(inner-metal.sized(round(.5/u))-other.sized(round(.2/u)), .58, .2)
            both = first+squares(inner-metal.sized(round(.3/u))-other.sized(round(.2/u))-first.sized(round(.2/u)), .30, .2)
            both = apart(both, .2)
            assert (both.space_check(round(.2/u)).is_empty() and both.separation_check(other, round(.2/u)).is_empty()
                    and both.separation_check(metal, round(.3/u)).is_empty() and (both & (metal+other)).is_empty()), (name, t)
            room[t] = both.area()*u*u
            change += both
            print('ROOM', name, t, round(room[t], 1), flush=True)
        for w in low:
            got = sum(room.get((w['x_um']+i*PITCH, w['y_um']+j*PITCH), 0) for i in range(10) for j in range(10))
            assert w['density']+got/size(w) >= lo+MARGIN/3, ('not enough room', name, w, got)
        new = have+change
        new.merge()
        what = 'added'
    for spec in dummy:
        i = fill.find_layer(*spec)
        if i is not None:
            for cell in fill.each_cell():
                cell.shapes(i).clear()
    ft.shapes(fill.layer(*dummy[0])).insert(new)
    result[name] = dict(windows=len(bad), action=what, islands=change.size(), area_um2=change.area()*u*u, worst_before=max(w['density'] for w in high) if high else min(w['density'] for w in low))
    print('REPAIR', name, result[name], flush=True)
assert result
fill.write(str(target))
report.write_text(json.dumps(dict(base_sha256=sha(basefile), input_fill_sha256=sha(fillfile), output_fill_sha256=sha(target), density_report_sha256=sha(density), margin=MARGIN, layers=result), indent=2)+'\n')
