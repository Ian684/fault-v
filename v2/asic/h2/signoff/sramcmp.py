# klayout -b -r sramcmp.py -rd a=<design gds> -rd b=<macro gds>: compare the SRAM macro subtree in a with the PDK macro
import pya
def load(p):
    ly = pya.Layout(); o = pya.LoadLayoutOptions(); o.warn_level = 0; ly.read(p, o); return ly
A, B = load(a), load(b)
name = "sky130_sram_2kbyte_1rw1r_32x512_8"
for tag, ly in (("design", A), ("macro", B)):
    c = ly.cell(name)
    if c is None:
        print(tag, "no cell", name); continue
    sub = [ly.cell(i).name for i in c.called_cells()]
    shapes = {}
    for li in ly.layer_indexes():
        info = ly.get_info(li)
        it = c.begin_shapes_rec(li); n = 0
        while not it.at_end(): n += 1; it.next()
        if n: shapes[(info.layer, info.datatype)] = n
    print(tag, "subcells", len(sub), "bbox", c.bbox().to_s(), "total shapes", sum(shapes.values()))
    print(tag, "layers", sorted(shapes.items())[:60])
    print(tag, "has bank in subtree:", any(s.endswith("_bank") for s in sub))
print("design top refs:", [A.cell(i).name for i in A.top_cell().called_cells()][:0] if False else "")
