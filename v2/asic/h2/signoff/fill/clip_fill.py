"""Remove whole dummy islands that are not completely inside the die (prBoundary 235/4 of the design's own top cell).

clip_fill.py <base GDS> <fill GDS> <new fill GDS> <report.json>
Magic fills the bounding box of the layout. The supply rings of a Caravel user_project_wrapper lie outside its 2920 x 3520 um user area, where the
harness puts its own fill; a die without shapes outside needs no change and the fill is passed on as it is. No limit is changed: the density,
grid and DRC checks after this run on the whole die as before.
"""
from pathlib import Path
import hashlib, json, os, shutil, sys, pya
TOP = os.environ.get('FV2_TOP') or 'fault_v_asic_top'
basefile, fillfile, target, report = map(Path, sys.argv[1:5]); assert not target.exists()
base = pya.Layout(); fill = pya.Layout(); base.read(str(basefile)); fill.read(str(fillfile))
assert base.dbu == fill.dbu; u = fill.dbu; ft = fill.top_cell()
die = pya.Region(base.cell(TOP).begin_shapes_rec(base.find_layer(235, 4))); die.merge()
assert die.count() == 1 and die.is_box()
box, removed = die.bbox(), {}
if box.contains(ft.bbox().p1) and box.contains(ft.bbox().p2):
    shutil.copyfile(fillfile, target)
else:
    for info in fill.layer_infos():
        i = fill.layer(info)
        outer = pya.Region(ft.begin_shapes_rec(i)); outer.merge()
        keep = outer.inside(die); gone = outer-keep
        if gone.is_empty():
            continue
        for cell in fill.each_cell():
            cell.shapes(i).clear()
        ft.shapes(i).insert(keep)
        left = pya.Region(ft.begin_shapes_rec(i))
        assert (left ^ (outer-gone)).is_empty() and (gone.inside(die)).is_empty()
        removed[f'{info.layer}/{info.datatype}'] = dict(islands=gone.size(), area_um2=gone.area()*u*u, partly_inside=gone.interacting(die).size())
        print('CLIP', info, removed[f'{info.layer}/{info.datatype}'], flush=True)
    fill.write(str(target))
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
report.write_text(json.dumps(dict(base_sha256=sha(basefile), input_fill_sha256=sha(fillfile), output_fill_sha256=sha(target), die_um=[box.right*u, box.top*u],
                                  removed_outside_die=removed), indent=2)+'\n')
print('FILL_CLIP', len(removed), 'layers changed', flush=True)
