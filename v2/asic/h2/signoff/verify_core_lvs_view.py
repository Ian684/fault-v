"""Independent check of the core-LVS interface view (review t6 #7, #8), read-only, KLayout Python.

usage (in the LibreLane image): python3 verify_core_lvs_view.py <source.gds> <core_lvs.gds> <badpin_lvs.gds> <out.json>
#8: for EVERY cell other than the SRAM macro: geometry per layer (XOR empty), text labels, and the child-instance list
    (master name, transform, array) are identical between the source GDS and the LVS view; the top-level SRAM instances
    are compared the same way. #7: in the bad-pin view, din0[0] of the SRAM view cell is displaced by exactly the 2 um the
    report states, and that displaced rectangle is NOT contained in the source macro metal (the containment test at the
    real displacement). Whether the bad view actually fails LVS is read from the so2 LVS metrics, not inferred here.
"""
import json, sys
from collections import Counter
import pya

import os
PPA = os.environ.get('FV2_PPA') or 'h2'
TOP = os.environ.get('FV2_TOP') or 'fault_v_asic_top'

src_p, view_p, bad_p, out_p = sys.argv[1:5]
NAME = "sky130_sram_2kbyte_1rw1r_32x512_8"
src, view, bad = pya.Layout(), pya.Layout(), pya.Layout()
src.read(src_p); view.read(view_p); bad.read(bad_p)

def insts(layout, cell):
    return Counter((layout.cell(i.cell_index).name, i.cplx_trans.to_s(), i.na, i.nb, i.a.to_s(), i.b.to_s())
                   for i in cell.each_inst())

def compare(a, b, label):
    bad_cells, checked = [], 0
    specs = {(i.layer, i.datatype) for i in a.layer_infos()} | {(i.layer, i.datatype) for i in b.layer_infos()}
    for cell in b.each_cell():
        if cell.name == NAME:
            continue
        ref = a.cell(cell.name)
        if ref is None:
            bad_cells.append([cell.name, "missing in source"]); continue
        if insts(a, ref) != insts(b, cell):
            bad_cells.append([cell.name, "child instances differ"])
        for sp in specs:
            ai, bi = a.find_layer(*sp), b.find_layer(*sp)
            ar = pya.Region(ref.shapes(ai)) if ai is not None else pya.Region()
            br = pya.Region(cell.shapes(bi)) if bi is not None else pya.Region()
            if not (ar ^ br).is_empty():
                bad_cells.append([cell.name, f"geometry {sp}"])
            at = Counter(s.text.to_s() for s in ref.shapes(ai).each() if s.is_text()) if ai is not None else Counter()
            bt = Counter(s.text.to_s() for s in cell.shapes(bi).each() if s.is_text()) if bi is not None else Counter()
            if at != bt:
                bad_cells.append([cell.name, f"labels {sp}"])
        checked += 1
    # every non-SRAM cell of the source must also be present in the view (nothing dropped)
    def reachable(layout):  # from the top, without descending into the SRAM macro (its interior is opaque in the view)
        seen, todo = set(), [layout.cell(TOP)]
        while todo:
            c = todo.pop()
            if c.name in seen:
                continue
            seen.add(c.name)
            if c.name != NAME:
                todo.extend(layout.cell(i.cell_index) for i in c.each_inst())
        return seen - {NAME}
    view_names = {c.name for c in b.each_cell() if c.name != NAME}
    dropped = sorted(reachable(a) - view_names)
    return {"view": label, "cells_checked": checked, "differences": bad_cells, "reachable_cells_dropped": dropped}

res = {"t6_8": [compare(src, view, "core_lvs"), compare(src, bad, "badpin_lvs")]}

# t6 #7: displacement of din0[0] in the bad view and containment at that displacement.
def pin_boxes(layout, layer=69):  # din0[0] is on met2 (69/20) in this macro view; collect boxes under its label
    cell = layout.cell(NAME); li = layout.find_layer(layer, 20)
    return sorted((s.box.left, s.box.bottom, s.box.right, s.box.top) for s in cell.shapes(li).each() if s.is_box()) if li is not None else []
good_cell, bad_cell = view.cell(NAME), bad.cell(NAME)
def label_pos(layout, cell, text):
    return [(s.text.trans.disp.x, s.text.trans.disp.y, layout.get_info(li).layer)
            for li in layout.layer_indexes() for s in cell.shapes(li).each() if s.is_text() and s.text.string == text]
gl, bl = label_pos(view, good_cell, "din0[0]"), label_pos(bad, bad_cell, "din0[0]")
shifts = sorted({(b[0] - g[0], b[1] - g[1]) for g, b in zip(sorted(gl), sorted(bl))})
# rectangles that differ between good and bad SRAM view cells
diff = {}
for li in view.layer_indexes():
    sp = (view.get_info(li).layer, view.get_info(li).datatype)
    bi = bad.find_layer(*sp)
    gr = pya.Region(good_cell.shapes(li)); br = pya.Region(bad_cell.shapes(bi)) if bi is not None else pya.Region()
    moved = br - gr
    if not moved.is_empty():
        si = src.find_layer(*sp)
        metal = pya.Region(src.cell(NAME).begin_shapes_rec(si)) if si is not None else pya.Region()
        diff[str(sp)] = {"moved_rects": moved.count(), "outside_source_metal_um2": round((moved - metal).area() * src.dbu ** 2, 4),
                         "contained_in_source_metal": (moved - metal).is_empty()}
res["t6_7"] = {"din0[0]_label_shift_dbu": shifts, "dbu_um": src.dbu, "moved_geometry_by_layer": diff,
               "containment_detects_real_shift": bool(diff) and all(not v["contained_in_source_metal"] for v in diff.values())}
res["pass"] = (all(not c["differences"] and not c["reachable_cells_dropped"] for c in res["t6_8"])
               and shifts == [(2000, 0)] and res["t6_7"]["containment_detects_real_shift"])
json.dump(res, open(out_p, "w"), indent=1)
print("VERIFY_CORE_LVS_VIEW", "PASS" if res["pass"] else "FAIL", json.dumps({k: res[k] for k in ("t6_7",)})[:400])
for c in res["t6_8"]:
    print(c["view"], "cells", c["cells_checked"], "diff", len(c["differences"]), "dropped", len(c["reachable_cells_dropped"]))
