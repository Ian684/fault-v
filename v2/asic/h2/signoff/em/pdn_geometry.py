"""G9 E43: power-grid geometry for the EM screen: minimum special-wire width per (net, layer) and cut count of every
power via (block vias from PDN generation, tech vias). openroad -python pdn_geometry.py <odb> > pdn_geometry.txt"""
import odb, os, sys, collections
db = odb.dbDatabase.create(); odb.read_db(db, sys.argv[1]); b = db.getChip().getBlock(); u = b.getDbUnitsPerMicron()
tech = db.getTech()
for l in tech.getLayers():
    print('LAYER', l.getName(), l.getType())
minw = collections.defaultdict(lambda: 1e9); vias = collections.Counter()
for net in os.environ.get('EM_NETS', 'VPWR VGND').split():
    n = b.findNet(net)
    for sw in n.getSWires():
        for s in sw.getWires():
            if s.isVia():
                v = s.getBlockVia() or s.getTechVia()
                if s.getBlockVia():
                    bv = s.getBlockVia(); p = bv.getViaParams() if bv.hasParams() else None
                    cuts = (p.getNumCutRows() * p.getNumCutCols()) if p else sum(1 for bx in bv.getBoxes() if bx.getTechLayer() and bx.getTechLayer().getType() == 'CUT')
                    vias[(net, bv.getBottomLayer().getName(), bv.getTopLayer().getName(), cuts)] += 1
                else:
                    tv = s.getTechVia(); cuts = sum(1 for bx in tv.getBoxes() if bx.getTechLayer().getType() == 'CUT')
                    vias[(net, tv.getBottomLayer().getName(), tv.getTopLayer().getName(), cuts)] += 1
            else:
                w = min(s.getDX(), s.getDY()) / u
                minw[(net, s.getTechLayer().getName())] = min(minw[(net, s.getTechLayer().getName())], w)
for k in sorted(minw): print('MINW', k, minw[k])
for k in sorted(vias): print('VIA', k, vias[k])
