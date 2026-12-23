import klayout.db as k, os, math
ly = k.Layout(); ly.read('/gds/user_project_wrapper.gds'); top = ly.top_cell(); u = ly.dbu; N = 'sky130_sram_2kbyte_1rw1r_32x512_8'; sram = ly.cell(N)
met4 = ly.find_layer(71, 20); obs = k.Region(); o = False; cur = ''
for line in open('/lef'):
    t = line.split()
    if not t: continue
    if t[0] == 'OBS': o = True
    elif t[0] == 'LAYER': cur = t[1]
    elif t[0] == 'RECT' and cur == 'met4' and o: obs.insert(k.Box(*[round(float(v)/u) for v in t[1:5]]))
obs.merge(); R = lambda v: round(v/u)
def mind(a, b):
    best = None
    for e in a.separation_check(b, R(3.0), False, k.Region.Euclidian).each():
        best = min(best, e.distance()) if best is not None else e.distance()
    return None if best is None else best*u
for ox, oy, win in ((1118.28, 1836.80, (1793, 2249, 1803, 2258)), (1118.28, 2406.80, (1793, 2403, 1803, 2412))):
    t = k.Trans(R(ox), R(oy)); w = k.Box(*[R(v) for v in win]); mine = k.Region()
    it = top.begin_shapes_rec_overlapping(met4, w)
    while not it.at_end():
        if not it.cell().name.startswith(N): mine.insert(it.shape().polygon.transformed(it.trans()))
        it.next()
    mine.merge(); ab = obs.transformed(t); real = k.Region(sram.begin_shapes_rec(met4)).transformed(t).merged()
    wide = ab.sized(-R(1.5)).sized(R(1.5)) & ab; rwide = (real.sized(-R(1.5)).sized(R(1.5)) & real) & k.Region(w)
    print(f'memory at {ox},{oy}: to abstract blockage {mind(mine, ab):.3f}, to its part wider than 3 um {mind(mine, wide):.3f}, to real metal {mind(mine, real):.3f} um; real metal wider than 3 um in the window: {rwide.count()}')
    for name, m in (('euclidean', k.Region.Euclidian), ('square', k.Region.Square)):
        print('   closer than 0.40 um to the wide part,', name, ':', mine.separation_check(wide, R(0.4), False, m).count(), '; closer than 0.30 um to any blockage:', mine.separation_check(ab, R(0.3), False, m).count())
