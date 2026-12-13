"""OpenROAD -python. H1 rc_inventory.py physical data, rc_strip.py and rc_clockonly.py."""
import json
import os
from pathlib import Path

import odb

db = odb.dbDatabase.create()
odb.read_db(db, os.environ['RC_IN'])
block = db.getChip().getBlock()
out = Path(os.environ['RC_OUT'])
assert not out.exists(), out
mode = os.environ['RC_MODE']


def term(pin):
    name, port = pin.rsplit('/', 1)
    inst = block.findInst(name) or block.findInst(name.replace('[', r'\[').replace(']', r'\]'))
    assert inst, pin
    t = inst.findITerm(port)
    assert t and t.getNet(), pin
    return t


def physical(inv):
    for r in inv['nets']:
        pin = r['sample']
        n = term(pin).getNet() if '/' in pin else block.findBTerm(pin).getNet()
        drivers, loads = [], []
        for t in n.getITerms():
            inst = t.getInst()
            name, master, port = inst.getName(), inst.getMaster().getName(), t.getMTerm().getName()
            if t.getIoType() == 'OUTPUT' and '__diode_' not in master:
                drivers.append(dict(instance=name, master=master, pin=port))
            else:
                loads.append(name + '/' + port)
        assert n.getName().replace('\\', '') == r['net'], (pin, n.getName(), r['net'])
        assert len(loads) == r['sinks'], (pin, len(loads), r['sinks'])
        w = n.getWire()
        r.update(net=n.getName(), drivers=drivers, loads=loads, sig_type=n.getSigType(),
                 bterm_driven=any(t.getIoType() == 'INPUT' for t in n.getBTerms()),
                 wire_um=w.getLength() / block.getDbUnitsPerMicron() if w else None)
    for h in inv['hold']:
        if not h['master']:
            continue
        t = term(h['endpoint'])
        assert t.getInst().getMaster().getName() == h['master']
        assert t.getNet().getName().replace('\\', '') == h['net']
        h['clock'] |= t.getNet().getSigType() == 'CLOCK'
        h['endpoint'] = t.getInst().getName() + '/' + t.getMTerm().getName()
    return inv


if mode == 'inventory':
    inv = physical(json.loads(Path(os.environ['RC_REPORT']).read_text()))
    out.write_text(json.dumps(inv, indent=2) + '\n')
elif mode == 'strip':
    for n in block.getNets():
        if n.getSigType() in ('POWER', 'GROUND') or n.isSpecial():
            continue
        if n.getWire() is not None:
            odb.dbWire_destroy(n.getWire())
        for guide in list(n.getGuides()):
            odb.dbGuide.destroy(guide)
    odb.write_db(db, str(out))
elif mode == 'clock':
    dirty = set(Path(os.environ['RC_DIRTY']).read_text().splitlines())
    clocks = 0
    for n in block.getNets():
        if n.getSigType() in ('POWER', 'GROUND'):
            continue
        assert n.getWire() is None, n.getName()
        if n.getName() in dirty and n.getSigType() == 'CLOCK':
            clocks += 1
        elif not n.isSpecial():
            n.setSpecial()
    print('RC_CLOCKONLY', clocks)
    if clocks:
        odb.write_db(db, str(out))
else:
    raise ValueError(mode)
