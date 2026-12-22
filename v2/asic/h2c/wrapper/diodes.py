"""Antenna diodes for a run: how many each violating net needs, as "cell" edits next to the violating pin.

diodes.py <antenna.rpt> <after> <standard-cell LEF> <prefix> <ops.json> [near]
near: later rounds, on the very piece of metal that violates (the pin's wires up to that layer).

Rule (tech LEF, side area): ratio <= 400 without diffusion, else 2609 + 400 per um2 of diffusion. A diode_2 adds 0.4347 um2 of
diffusion and, as the library LEF counts it, 0.4347 um2 of gate area.
"""
import json
import math
import re
import sys

rpt, after, lef, prefix, out = sys.argv[1:6]
how = sys.argv[6] if len(sys.argv) > 6 else "far"
DIODE, MARGIN = 0.4347, 1.08
gate, name, pin = {}, None, None
for line in open(lef):
    p = line.split()
    if p[:1] == ["MACRO"]: name = p[1]
    elif p[:1] == ["PIN"]: pin = p[1]
    elif p[:1] == ["ANTENNAGATEAREA"]: gate[name, pin] = float(p[1])
at = {}
for line in open(after):
    m = re.match(r"(.*) (\S+) \{(-?\d+) (-?\d+)\} \S+$", line)
    if m: at[m[1].strip("{}").replace("\\", "")] = (int(m[3]), int(m[4]))
seen, net, cell, layer, kind, val = {}, None, None, None, None, None
for line in open(rpt):  # net -> layer -> {(inst, pin): (ratio, required, gate area)}
    if m := re.match(r"Net: (\S+)", line): net = m[1]
    elif m := re.match(r"\s+Pin: +(\S+)/(\S+) \((\S+)\)", line): cell = m.groups()
    elif m := re.match(r"\s+Layer: (\S+)", line): layer = m[1]
    elif m := re.match(r"\s+(Partial|Cumulative) area ratio: +([\d.]+)", line): kind, val = m[1], float(m[2])
    elif (m := re.match(r"\s+Required ratio: +([\d.]+) \((Side area)\)", line)) and kind == "Partial":
        seen.setdefault(net, {}).setdefault(layer, {})[cell[0].replace("\\", ""), cell[1]] = (val, float(m[1]), gate[cell[2], cell[1]])
ops = []
for net, layers in seen.items():
    placed = {}  # (pin, layer) -> diodes; a pin on a lower layer keeps its own when the layers above join the pieces
    for layer in sorted(layers.keys()-{"li1"}, key=("met1", "met2", "met3", "met4", "met5").index):  # li1: cell-internal, limit 75
        pins, pieces_ = layers[layer], {}
        for q, (val, req, g) in pins.items():  # pins on the same piece of metal show the same ratio
            pieces_.setdefault((round(val, 1), req), []).append((q, g))
        for (val, req), group in pieces_.items():
            if val <= req: continue
            area_g, have = sum(g for _, g in group), sum(v for (p, _), v in placed.items() if p in {q for q, _ in group})
            diff = (req-2609)/400+0.0225 if req > 2609 else 0
            n = next(n for n in range(1, 60) if val*area_g*MARGIN/(area_g+DIODE*n) <= 2609+400*(diff+DIODE*n-0.0225))
            if n > have: placed[group[0][0], int(layer[3])-1] = n-have
    for ((cell, pin), top), n in placed.items():
        for i in range(n):
            ops.append(["cell", f"{prefix}_{len(ops)}", "sky130_fd_sc_hd__diode_2", *at[cell], 60000 if how == "far" else 12000, [["DIODE", net, how if how == "far" else [cell, pin, top]]]])
json.dump(ops, open(out, "w"))
print("nets", len({o[6][0][1] for o in ops}), "diodes", len(ops))
