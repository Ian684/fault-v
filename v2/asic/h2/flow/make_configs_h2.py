"""G9: H2 stage configs from the H1 stage configs (v2/asic/h1flow_ref, copied from W24 ppa/h1/cand_gap90x95).

Same method as H1 (make_configs.py): every setting is copied from the H1 floorplan / placement-CTS / late-repair /
routing configs. Changed: paths (H2 netlist, this implementation directory), and the die/core/SRAM geometry, which
is recomputed with H1's formula from the SRAM pitches given on the command line (H1 used 773 x 512).
Usage: python3 make_configs_h2.py <impl_dir_in_container> <netlist_in_container> <col_pitch> <row_pitch> <out_dir>
"""
import json, math, sys
from pathlib import Path
here = Path(__file__).resolve().parent
ref = here.parent.parent / 'h1flow_ref'
wd, netlist, COL_PITCH, ROW_PITCH, out = sys.argv[1].rstrip('/') + '/', sys.argv[2], float(sys.argv[3]), float(sys.argv[4]), Path(sys.argv[5])
W, H, EDGE, SITE, ROW = 683.1, 416.54, 120, 0.46, 2.72
xs = [EDGE + i * COL_PITCH for i in range(3)]
ys = [EDGE + j * ROW_PITCH for j in range(6)]
die = [0, 0, math.ceil(xs[-1] + W + EDGE), math.ceil(ys[-1] + H + EDGE)]
lo = (80.04, 81.6)
core_hi = (lo[0] + int((die[2] - (2500 - 2419.6) - lo[0]) / SITE + 1e-9) * SITE,
           lo[1] + int((die[3] - (3300 - 3217.76) - lo[1]) / ROW + 1e-9) * ROW)
names = [f'u_soc.u_imem.banks[{i}].u_sram' for i in range(8)] + [f'u_soc.u_dmem.banks[{i}].u_sram' for i in range(8)] + \
        [f'u_soc.u_scratch.banks[{i}].u_sram' for i in range(2)]
locations = [(x, y) for y in ys for x in xs]
M = 'sky130_sram_2kbyte_1rw1r_32x512_8'
macros = {M: {'instances': {n: {'location': list(p), 'orientation': 'N'} for n, p in zip(names, locations)},
              'lef': ['/work/macros/sky130_sram_2kbyte_1rw1r_32x512_8.antenna.lef'],
              'lib': {'*_tt_025C_1v80': ['/work/macros/sky130_sram_2kbyte_1rw1r_32x512_8_TT_1p8V_25C.lib']},
              'gds': ['/work/macros/sky130_sram_2kbyte_1rw1r_32x512_8.orphan_trim_dedup.gds']}}
geo = {'DIE_AREA': die, 'CORE_AREA': [lo[0], lo[1], round(core_hi[0], 2), round(core_hi[1], 2)], 'MACROS': macros}
H1WD = '/work/ppa/h1/cand_gap90x95/'
def load(name):
    t = (ref / name).read_text().replace(H1WD, wd).replace('/work/design/mapped_top.v', netlist)
    c = json.loads(t)
    assert '/work/routing/' not in json.dumps({k: v for k, v in c.items() if k != 'MACROS'}), name
    c.update(geo)
    return c
out.mkdir(parents=True, exist_ok=True)
for name in ('config_floorplan.json', 'config_place.json', 'config_late.json', 'config_route.json'):
    c = load(name)
    if name == 'config_late.json':
        c.pop('DIE_AREA'); c.pop('CORE_AREA')
    (out / name).write_text(json.dumps(c, indent=2) + '\n')
summary = {'die_um': die[2:], 'die_mm2': die[2] * die[3] / 1e6, 'core': geo['CORE_AREA'], 'macro_x': xs, 'macro_y': ys,
           'col_gap_um': COL_PITCH - W, 'row_gap_um': ROW_PITCH - H}
(out / 'geometry.json').write_text(json.dumps(summary, indent=2) + '\n')
print(json.dumps(summary))
