"""sram_macro_diff.py <original.gds> <used.gds> <out.json>: what differs between the OpenRAM macro as released and the one in our layouts.

Runs in KLayout's Python. Compares every layer of the flattened top cell (exclusive or of the merged shapes) and lists what
is left, looks for vias and other metal 2 that touch the removed piece, and compares the texts.
"""
import hashlib
import json
import sys

import pya

TOP = "sky130_sram_2kbyte_1rw1r_32x512_8"
VIA1, MET2, VIA2 = (68, 44), (69, 20), (69, 44)


def load(path):
    layout = pya.Layout()
    layout.read(path)
    assert layout.dbu == 0.001 and layout.cell(TOP) is not None
    return layout


def shapes(layout, layer):
    index = layout.find_layer(*layer)
    region = pya.Region(layout.cell(TOP).begin_shapes_rec(index)) if index is not None else pya.Region()
    return region.merged()


def texts(layout):
    found = []
    for info in layout.layer_infos():
        it = layout.cell(TOP).begin_shapes_rec(layout.find_layer(info))
        it.shape_flags = pya.Shapes.STexts
        while not it.at_end():
            text = it.shape().text.transformed(it.trans())
            found.append((info.layer, info.datatype, text.string, text.x, text.y))
            it.next()
    return sorted(found)


old, new = load(sys.argv[1]), load(sys.argv[2])
layers = sorted({(i.layer, i.datatype) for layout in (old, new) for i in layout.layer_infos()})
changed = {}
for layer in layers:
    a, b = shapes(old, layer), shapes(new, layer)
    gone, added = a - b, b - a
    if not gone.is_empty() or not added.is_empty():
        changed["{}/{}".format(*layer)] = dict(
            removed=[[v * .001 for v in (p.bbox().left, p.bbox().bottom, p.bbox().right, p.bbox().top)] for p in gone.each()],
            added=added.count(), removed_um2=round(gone.area() * 1e-6, 4))
strip = shapes(old, MET2) - shapes(new, MET2)
whole = shapes(old, MET2).interacting(strip)
result = dict(
    original_sha256=hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest(), used_sha256=hashlib.sha256(open(sys.argv[2], "rb").read()).hexdigest(),
    layers_compared=len(layers), changed=changed, strip_is_a_whole_piece_of_metal=(whole ^ strip).is_empty(),
    vias_on_the_strip=(shapes(old, VIA1) & strip).count() + (shapes(old, VIA2) & strip).count(), same_texts=texts(old) == texts(new), texts=len(texts(old)))
open(sys.argv[3], "w").write(json.dumps(result, indent=1) + "\n")
print(json.dumps(result, indent=1))
