"""H1 rc_guides2.py: rc_guides.py plus upper-layer clock guides: the dirty CLOCK nets take their guides from the clock-only global route
(RC_GLOBAL_CLOCK, met3-met5), all other dirty nets from the normal global route (RC_GLOBAL). Cells, logical graph and every
retained wire must be identical before and after. Env RC_PARTIAL, RC_GLOBAL, RC_GLOBAL_CLOCK, RC_DIRTY, RC_OUT. openroad -python."""
import collections, hashlib, os, struct
from pathlib import Path
import odb
out = Path(os.environ['RC_OUT'])
assert not out.exists(), out

def load(p):
    d = odb.dbDatabase.create()
    odb.read_db(d, p)
    return d, d.getChip().getBlock()

def cells(block):
    return {i.getName(): (i.getMaster().getName(), str(i.getOrient()), tuple(i.getLocation())) for i in block.getInsts()}

def graph(block):
    return {n.getName(): (str(n.getSigType()), tuple(sorted((t.getInst().getName(), t.getMTerm().getName()) for t in n.getITerms())),
                          tuple(sorted(t.getName() for t in n.getBTerms()))) for n in block.getNets()}

def wires(block):
    res = {}
    for n in block.getNets():
        w = n.getWire()
        if w is None:
            continue
        h = hashlib.sha256()
        for j in range(w.length()):
            h.update(struct.pack('<BI', w.getOpcode(j), w.getData(j) & 0xffffffff))
        res[n.getName()] = h.hexdigest()
    return res

def guide_sig(q):
    via, box = q.getViaLayer(), q.getBox()
    return (q.getLayer().getName(), via.getName() if via else q.getLayer().getName(),
            (box.xMin(), box.yMin(), box.xMax(), box.yMax()), bool(q.isCongested()), bool(q.isConnectedToTerm()), bool(q.isJumper()))

d, b = load(os.environ['RC_PARTIAL'])
gd, gb = load(os.environ['RC_GLOBAL'])
cd, cb = load(os.environ['RC_GLOBAL_CLOCK']) if os.environ.get('RC_GLOBAL_CLOCK') else (None, None)
u = b.getDbUnitsPerMicron()
c0, g0, w0 = cells(b), graph(b), wires(b)
for other, tag in ((gb, 'global'), (cb, 'clock global')):
    if other is None:
        continue
    assert cells(other) == c0, 'cells differ: ' + tag
    assert graph(other) == g0, 'logical graph differs: ' + tag
dirty = [x for x in Path(os.environ['RC_DIRTY']).read_text().split('\n') if x]
count, clock_nets = 0, 0
for name in dirty:
    n = b.findNet(name)
    assert n, name
    assert n.getWire() is None, ('dirty net still has a wire', name)
    is_clock = g0[name][0] == 'CLOCK'
    assert not is_clock or cb is not None, name
    src = (cb if is_clock else gb).findNet(name)
    assert src, name
    for q in list(n.getGuides()):
        odb.dbGuide.destroy(q)
    sigs = sorted(guide_sig(q) for q in src.getGuides())
    terms = len(g0[name][1]) + len(g0[name][2])
    assert sigs or terms < 2, ('no fresh guide', name)
    if is_clock:
        clock_nets += 1
        per = collections.Counter()
        for layer, via, box, *_ in sigs:
            per[layer] += round(max(box[2] - box[0], box[3] - box[1]) / u)
        print('RC_CLOCK_GUIDES', name, dict(sorted(per.items())))
    for layer, via, box, congested, connected, jumper in sigs:
        q = odb.dbGuide_create(n, d.getTech().findLayer(layer), d.getTech().findLayer(via), odb.Rect(*box), congested)
        assert q
        q.setIsConnectedToTerm(connected)
        q.setIsJumper(jumper)
        count += 1
    assert sorted(guide_sig(q) for q in n.getGuides()) == sigs, name
unrouted = [n.getName() for n in b.getNets() if n.getWire() is None and str(n.getSigType()) not in ('POWER', 'GROUND')
            and len(g0[n.getName()][1]) + len(g0[n.getName()][2]) >= 2]
assert set(unrouted) <= set(dirty), sorted(set(unrouted) - set(dirty))[:10]
assert cells(b) == c0 and graph(b) == g0 and wires(b) == w0
odb.write_db(d, str(out))
print('RC_GUIDES_DONE dirty', len(dirty), 'clock_nets_upper', clock_nets, 'guides', count, 'retained_wires', len(w0), out)
