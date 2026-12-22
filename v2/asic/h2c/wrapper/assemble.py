"""Move the signed H2C layout into the fixed Caravel user_project_wrapper frame (DEF to DEF).

assemble.py <core edit.def> <template user_project_wrapper.def> <out.def> <names.json>

Everything of the core (cells, wires, power grid) moves by one vector and stays otherwise as it is. The block pins and the die come
from the template. Core ports become internal nets, or take the name of the wrapper port they map to. The eight supply rings are
drawn at the template positions; every 3 um met5 strap of the core runs out to its ring (VPWR to vccd1, VGND to vssd1).
The wrapper logic (reset, release pipe, clamps, constants) and the wires to the pins are added afterwards by eco_c4j.py.
"""
import json
import re
import sys

DX, DY = 8280, 6800  # whole routing pitches on every layer (0.46, 0.92 / 0.34, 0.68, 3.4 um), so the core stays on the track grid
W, H = 2920000, 3520000
core, template, out, names = sys.argv[1:5]
PORT = {"clk": "wb_clk_i"}  # core ports wired straight to a wrapper pin of another name; the Wishbone inputs keep their names
LA = {**{f"debug_status[{i}]": i for i in range(32)}, **{f"fault_pc[{i}]": 32+i for i in range(32)},
      **{f"fault_addr[{i}]": 64+i for i in range(32)}, **{f"trap_cause[{i}]": 96+i for i in range(32)}}
SUPPLY = {"VPWR": "vccd1", "VGND": "vssd1"}
# ring order from the die edge outwards; left met4 x0, right x0, bottom met5 y0, top y0 (template, um x 1000)
RING = {"vccd1": 0, "vssd1": 1, "vccd2": 2, "vssd2": 3, "vdda1": 4, "vssa1": 5, "vdda2": 6, "vssa2": 7}
WID, PITCH = 3100, 4800


def ring(net):
    k = RING[net]
    return dict(left=-10030-k*PITCH, right=2926550+k*PITCH, bottom=-4670-k*PITCH, top=3521250+k*PITCH)


def esc(n):
    return n  # block pins and their nets are written with plain bus brackets, unlike flattened internal names


def shift(text):
    """Move every ( x y [ext] ) point. RECT offsets are relative and stay."""
    def move(m):
        if m[1]:
            return m[0]
        x = m[2] if m[2] == "*" else str(int(m[2])+DX)
        y = m[3] if m[3] == "*" else str(int(m[3])+DY)
        return f"( {x} {y}{m[4]} )"
    return re.sub(r"(RECT )?\( (-?\d+|\*) (-?\d+|\*)((?: -?\d+)*) \)", move, text)


pins = open(template).read()
pins = pins[pins.index("\nPINS"):pins.index("END PINS")].split("\n    - ")[1:]
signal = [p for p in pins if "+ SPECIAL" not in p]
port_names = [p.split()[0] for p in signal]
src, dst = open(core), open(out, "w")
section, net_of, report, header = None, {}, dict(offset=[DX, DY], ports={}, la={}, inner={}), []


def put(*lines):
    for line in lines:
        dst.write(line if line.endswith("\n") else line+"\n")


straps = []
for line in src:
    key = line.split(" ", 1)[0].strip()
    if line.startswith("DESIGN "):
        put("DESIGN user_project_wrapper ;")
    elif key == "DIEAREA":
        put(f"DIEAREA ( 0 0 ) ( {W} {H} ) ;")
    elif key == "ROW":
        p = line.split()
        p[3], p[4] = str(int(p[3])+DX), str(int(p[4])+DY)
        put(" ".join(p))
    elif key == "TRACKS":
        p = line.split()
        size, d, step = (W, DX, int(p[6])) if p[1] == "X" else (H, DY, int(p[6]))
        first = (int(p[2])+d) % step
        put(f"TRACKS {p[1]} {first} DO {(size-first)//step+1} STEP {step} LAYER {p[8]} ;")
    elif key == "GCELLGRID":
        p = line.split()
        put(f"GCELLGRID {p[1]} 0 DO {(W if p[1] == 'X' else H)//6900+1} STEP 6900 ;")
    elif key == "VIAS":
        section = "VIAS"
        put(f"VIAS {int(line.split()[1])+1} ;",
            "    - ring_corner_3100 + VIARULE M4M5_PR + CUTSIZE 800 800  + LAYERS met4 via4 met5  + CUTSPACING 800 800  "
            "+ ENCLOSURE 350 350 350 350  + ROWCOL 2 2  ;")
    elif key == "PINS":  # remember which net each core port sits on, then write the template pins
        name = None
        for line in src:
            if line.startswith("END PINS"):
                break
            if line.startswith("    - "):
                p = line.split()
                net_of[p[1]] = p[p.index("NET")+1]
        table = {}
        for old, new in PORT.items():
            n = net_of[old]
            table[new] = new if n == old else n
            report["ports"][new] = table[new]
        put(f"PINS {len(signal)+8} ;")
        for text in signal:
            name = text.split()[0]
            text = re.sub(r"\+ NET \S+", lambda _: "+ NET "+esc(table.get(name, name)) if name in table else "+ NET "+esc(name), text, count=1)
            put("    - "+text.replace(name, esc(name), 1).rstrip())
        for net in RING:
            r = ring(net)
            x0, x1, y0, y1 = r["left"], r["right"]+WID, r["bottom"], r["top"]+WID
            use = "GROUND" if net.startswith("vss") else "POWER"
            put(f"    - {net} + NET {net} + SPECIAL + DIRECTION INOUT + USE {use}", "      + PORT")
            for l, a, b, c, d in (("met4", x0, y0, x0+WID, y1), ("met4", x1-WID, y0, x1, y1), ("met5", x0, y0, x1, y0+WID), ("met5", x0, y1-WID, x1, y1)):
                put(f"        + LAYER {l} ( {a} {b} ) ( {c} {d} )")
            put("        + FIXED ( 0 0 ) N ;")
        put("END PINS")
    elif key in ("COMPONENTS", "SPECIALNETS", "NETS", "BLOCKAGES"):
        section = key
        if key == "SPECIALNETS":
            put("SPECIALNETS 8 ;")
        elif key == "NETS":
            header = line
        else:
            put(line)
    elif key == "END":
        if section == "SPECIALNETS":
            for net in list(RING)[2:]:
                r = ring(net)
                put(f"    - {net} ( PIN {net} ) + USE {'GROUND' if net.startswith('vss') else 'POWER'}")
                put(*[("      + ROUTED " if i == 0 else "      NEW ")+t for i, t in enumerate(ring_wires(net))], "      ;")
        if section == "NETS":
            pass
        section = None
        put(line)
    elif section in ("COMPONENTS", "BLOCKAGES"):
        put(shift(line))
    elif section == "SPECIALNETS":
        def ring_wires(net):
            r, h = ring(net), WID//2
            x0, x1, y0, y1 = r["left"]+h, r["right"]+h, r["bottom"]+h, r["top"]+h
            t = [f"met4 {WID} + SHAPE RING ( {x} {y0-h} ) ( * {y1+h} )" for x in (x0, x1)]
            t += [f"met5 {WID} + SHAPE RING ( {x0-h} {y} ) ( {x1+h} * )" for y in (y0, y1)]
            return t+[f"met4 0 + SHAPE RING ( {x} {y} ) ring_corner_3100" for x in (x0, x1) for y in (y0, y1)]
        if line.startswith("    - "):
            old = line.split()[1]
            cur = SUPPLY[old]
            put(shift(line).replace(f"- {old} ( PIN {old} )", f"- {cur} ( PIN {cur} )"))
            straps = []
            continue
        m = re.search(r"met5 3000 \+ SHAPE STRIPE \( (\d+) (\d+) \) \( (\d+) (\*|\d+) \)", line)
        if m and int(m[1]) == 55040 and int(m[3]) == 2848480:
            assert m[4] in ("*", m[2]), line
            straps.append((int(m[2])+DY, int(m[1])+DX, int(m[3])+DX))
        text = shift(line).rstrip()
        if text.endswith(";"):  # last line of the net: add the ring and the strap extensions
            assert len(straps) >= 10, (cur, len(straps))  # without them the ring, the supply pin, is connected to nothing
            put(text[:-1].rstrip())
            put(*["      NEW "+t for t in ring_wires(cur)])
            r = ring(cur)
            for y, a, b in straps:
                xl, xr = r["left"]+WID//2, r["right"]+WID//2
                put(f"      NEW met5 3000 + SHAPE STRIPE ( {xl-WID//2} {y} ) ( {a+1500} * )", f"      NEW met5 3000 + SHAPE STRIPE ( {b-1500} {y} ) ( {xr+WID//2} * )")
                put(*[f"      NEW met4 0 + SHAPE STRIPE ( {x} {y} ) ring_corner_3100" for x in (xl, xr)])
            report.setdefault("straps", {})[cur] = len(straps)
            put("      ;")
        else:
            put(text)
    elif section == "NETS":
        if header:  # count is written once the list is known
            body = [line]+[x for x in iter(src.readline, "END NETS\n")]
            nets, cur = [], []
            for x in body:
                if x.startswith("    - ") and cur:
                    nets.append(cur)
                    cur = []
                cur.append(x)
            nets.append(cur)
            nets = [b for b in nets if b[0].split()[1] not in SUPPLY]  # the supplies are special nets; this is only their pin list
            have = set()
            for block in nets:
                name = block[0].split()[1]
                plain = name.replace("\\", "")
                text = shift("".join(block))
                for p in [p for p, n in net_of.items() if n == name]:
                    q = p.replace("\\", "")
                    text = text.replace(f" ( PIN {p} )", "", 1)
                    if q in LA:
                        report["la"][LA[q]] = name
                    elif q in PORT:
                        new = PORT[q]
                        text = text.replace(f"- {name} ", f"- {name} ( PIN {esc(new)} ) ", 1)
                        if name == p:
                            text = text.replace(f"- {name} ", f"- {esc(new)} ", 1)
                            name = esc(new)
                    elif q in port_names and re.match("wbs_(dat_o|ack_o)", q):  # driven through a buffer: the port net is another one
                        inner = "core_"+q.replace("[", "_").replace("]", "")
                        assert name == p
                        text = text.replace(f"- {name} ", f"- {inner} ", 1)
                        name = inner
                    elif q in port_names:
                        text = text.replace(f"- {name} ", f"- {name} ( PIN {p} ) ", 1)
                    else:
                        report["inner"][q] = name  # reached through repeaters, or not connected (trap_seen)
                have.update(re.findall(r"\( PIN (\S+) \)", text))
                block[:] = [text]
            extra = [n for n in port_names if esc(n) not in have]
            put(f"NETS {len(nets)+len(extra)} ;")
            for block in nets:
                put(block[0])
            for n in extra:
                put(f"    - {esc(n)} ( PIN {esc(n)} ) + USE SIGNAL ;")
            put("END NETS")
            section, header = None, []
            report["new_ports"] = len(extra)
    else:
        put(line)
dst.close()
assert sorted(report["la"]) == list(range(128)), len(report["la"])
json.dump(report, open(names, "w"), indent=1)
print({k: (v if k != "la" else len(v)) for k, v in report.items()})
