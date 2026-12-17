"""E49 equal-area layer: G10 per-cell cycle ratios (B10 vs B4/B5P/B5, evidence/g10/pairs_table.txt) divided by the
std-cell area ratio from one synthesis flow (LibreLane Yosys, sky130_fd_sc_hd, AREA 0, flatten, 40 ns; evidence/e49).
ratio_per_area = cycle_ratio * area_baseline / area_H2  (> 1: H2 does more work per cycle per um^2).
Usage: python e49_equal_area.py <v2 dir>"""
import json, math, re, sys
from pathlib import Path
v2 = Path(sys.argv[1]); ev = v2 / 'evidence' / 'e49'
def area(f):
    d = json.loads((ev / f).read_text()); d = d.get('design', d); return float(d['area']), int(d['num_cells'])
A = {'B4': area('stat_b4_picorv32.json'), 'B5P': area('stat_b5p_cv32e40p.json'), 'B5': area('stat_b5_cv32e40p_pulp.json')}
H2 = area('stat_h2_s1.json')
rows = []
for line in (v2 / 'evidence' / 'g10' / 'pairs_table.txt').read_text().splitlines():
    m = re.match(r'(\S+)\s+(\d+)\s+(B4|B5P|B5)->B10\s+n=\S+\s+med=([\d.]+)\s+ci=\[([\d.]+),([\d.]+)\]', line)
    if m:
        b = m[3]; r = float(m[4]); k = A[b][0] / H2[0]
        rows.append(dict(cell=f'{m[1]}/{m[2]}', base=b, cycle_ratio=r, area_ratio_base_over_h2=round(k, 4),
                         per_area=round(r * k, 4), per_area_ci=[round(float(m[5]) * k, 4), round(float(m[6]) * k, 4)]))
summ = {}
for b in A:
    xs = [r['per_area'] for r in rows if r['base'] == b]; cs = [r['cycle_ratio'] for r in rows if r['base'] == b]
    summ[b] = dict(cells=len(xs), area_um2=A[b][0], cells_std=A[b][1], geomean_cycle=round(math.exp(sum(map(math.log, cs)) / len(cs)), 3),
                   geomean_per_area=round(math.exp(sum(map(math.log, xs)) / len(xs)), 3), min_per_area=min(xs), max_per_area=max(xs),
                   cells_below_1=[r['cell'] for r in rows if r['base'] == b and r['per_area'] < 1])
out = dict(h2_area_um2=H2[0], h2_cells=H2[1], baselines=summ, rows=rows)
print(json.dumps(out, indent=1)[:3000])
(ev / 'equal_area.json').write_text(json.dumps(out, indent=1) + '\n')
