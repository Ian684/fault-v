"""G9 E43 average-EM screen (conservative). Usage: check_em_h2.py <tech.lef> <pdn_geometry.txt> <out.json> <em-NET.rpt>...

psm (analyze_power_grid -enable_em) writes the current of every power-grid resistor: same-layer segments and vias between
layers. Each current is checked against the tech LEF DCCURRENTDENSITY AVERAGE limit as if the segment had the narrowest
width of that net's special wires on that layer (mA/um x width) and as if the via had a single cut (mA per via). Both are
worst cases, so a pass here implies a pass with the true widths and cut counts. Exit 1 on any violation.
"""
import json
import re
import sys
from pathlib import Path

CUT = {('li1', 'met1'): 'mcon', ('met1', 'met2'): 'via', ('met2', 'met3'): 'via2', ('met3', 'met4'): 'via3',
       ('met4', 'met5'): 'via4'}


def limits(lef_text):
    out, layer = {}, None
    for line in lef_text.splitlines():
        m = re.match(r'\s*LAYER\s+(\S+)', line)
        if m:
            layer = m[1]
        m = re.match(r'\s*DCCURRENTDENSITY\s+AVERAGE\s+([0-9.eE+-]+)', line)
        if m and layer:
            out[layer] = float(m[1])
    return out


def widths(text):
    out = {}
    for m in re.finditer(r"MINW \('(\w+)', '(\w+)'\) ([0-9.]+)", text):
        out[(m[1], m[2])] = float(m[3])
    return out


def screen(lim, minw, net, lines):
    worst = {}
    for line in lines:
        p = line.strip().split(',')
        if len(p) != 7 or not re.match(r'-?[0-9]', p[6]):
            continue
        a, b, ma = p[0], p[3], abs(float(p[6])) * 1e3
        if a == b:
            key, allowed = a, lim[a] * minw[(net, a)]
        else:
            cut = CUT[tuple(sorted((a, b), key=lambda x: int(x[-1]) if x[-1].isdigit() else 0))]
            key, allowed = f'{a}->{b} ({cut})', lim[cut]
        ratio = ma / allowed
        if key not in worst or ratio > worst[key]['ratio']:
            worst[key] = dict(current_mA=ma, allowed_mA=allowed, ratio=ratio, resistor=line.strip())
    return worst


def main(argv):
    lef, geo, out, *reports = argv
    lim, minw = limits(Path(lef).read_text()), widths(Path(geo).read_text())
    result = {'method': 'conservative: narrowest special wire per layer, single-cut vias, tech LEF DCCURRENTDENSITY AVERAGE',
              'limits': lim, 'min_width_um': {f'{n}/{l}': w for (n, l), w in minw.items()}, 'nets': {}}
    for rpt in reports:
        net = re.search(r'em-(\w+)\.rpt$', rpt)[1]
        with open(rpt) as f:
            result['nets'][net] = screen(lim, minw, net, f)
    ratios = [v['ratio'] for n in result['nets'].values() for v in n.values()]
    result['worst_ratio'] = max(ratios)
    result['pass'] = bool(ratios) and max(ratios) <= 1.0
    Path(out).write_text(json.dumps(result, indent=1) + '\n')
    print('EM_SCREEN', 'PASS' if result['pass'] else 'FAIL', 'worst_ratio', round(result['worst_ratio'], 4))
    return 0 if result['pass'] else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
