# klayout -b -r tops.py -rd gds=<file>: list top cells with their bbox
import pya
ly = pya.Layout(); o = pya.LoadLayoutOptions(); o.warn_level = 0
ly.read(gds, o)
for c in ly.top_cells():
    print("TOP", c.name, c.bbox().to_s(), "insts", c.child_instances())
print("ncells", ly.cells())
