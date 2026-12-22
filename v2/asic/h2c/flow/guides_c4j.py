"""Route guides from the finished wires, for every net whose wiring differs from the reference layout.

guides_c4j.py <edit.def> <reference edit.def> <guides.tsv>      net layer x0 y0 x1 y1, on the 6.9 um GCell grid
The stub and repair tools add wires without guides; the native router refuses a pin that no guide visits (DRT-0222).
"""
from collections import defaultdict
import sys

G = 6900
SPAN = {"L1M1": ("li1", "met1"), "M1M2": ("met1", "met2"), "M2M3": ("met2", "met3"), "M3M4": ("met3", "met4"), "M4M5": ("met4", "met5")}


def nets(path):
    out, name, live = defaultdict(list), None, False
    for line in open(path):
        if line.startswith("NETS "): live = True
        elif line.startswith("END NETS"): break
        elif live:
            if line.startswith("    - "): name = line.split()[1]
            if "NEW " in line or "ROUTED " in line: out[name].append(line.replace("+ ROUTED", "NEW").strip().rstrip(";").strip())
    return out


new, old = nets(sys.argv[1]), nets(sys.argv[2])
count = 0
with open(sys.argv[3], "w") as f:
    for name, lines in new.items():
        if sorted(lines) == sorted(old.get(name, [])): continue
        count += 1
        boxes = set()
        for line in lines:
            p = line.split()
            k = p.index("(")
            e = p.index(")", k)
            x, y, rest = int(p[k+1]), int(p[k+2]), p[e+1:]
            if not rest or rest[0] == "RECT": continue
            if rest[0] == "(":
                X = x if rest[1] == "*" else int(rest[1]); Y = y if rest[2] == "*" else int(rest[2])
                layers = (p[1],)
            else:
                X, Y, layers = x, y, SPAN[rest[0][:4]]
            m = 2800 if rest[0][:4] == "L1M1" else 0  # a pin can straddle a GCell edge: cover all of it
            box = (min(x, X)-m)//G*G, (min(y, Y)-m)//G*G, (max(x, X)+m)//G*G+G, (max(y, Y)+m)//G*G+G
            boxes |= {(l, *box) for l in layers}
        for b in sorted(boxes): print(name, *b, sep="\t", file=f)
print("nets", count, "of", len(new))
