"""Hand edit for the last short of r38: move the bank_data[206] / net749 crossing out of the bank-5 corner.

Left of x 1777.67 bank_data[206] runs above net749, after the turn it is the inner track, so the two must cross once.
Extend the existing met2 hop of [206] at x 1777.67 one more track down and swap the two tracks from there on.
swap_c4j.py <out run dir> <base run dir with edit.def>
"""
from pathlib import Path
import sys

out, base = Path(sys.argv[1]), Path(sys.argv[2])
A, B = r"u_soc.u_dmem.bank_data\[206\]", "net749"


def h(y, x, X, layer="met1"): return (layer, x, y, X, y)
def v(x, y, Y, layer="met1"): return (layer, x, y, x, Y)


REMOVE = {
    A: [v(1777670, 2399210, 2399890, "met2"), ("met1", 1777670, 2399210, "M1M2_PR"), h(2399210, 1777670, 1784570),
        v(1784570, 2399210, 2399550), h(2399550, 1784570, 1785950), v(1785950, 2399550, 2399890),
        h(2399890, 1785950, 1793725), v(1793725, 2399890, 2406690)],
    B: [h(2398870, 1769850, 1790090), v(1790090, 2398870, 2399550), h(2399550, 1790090, 1793285),
        v(1793285, 2399550, 2407370)],
}
ADD = {
    A: [v(1777670, 2398870, 2399890, "met2"), ("met1", 1777670, 2398870, "M1M2_PR"), h(2398870, 1777670, 1790090),
        v(1790090, 2398870, 2399550), h(2399550, 1790090, 1793445), v(1793445, 2399550, 2399830),
        h(2399830, 1793445, 1793725), v(1793725, 2399830, 2406690)],
    B: [h(2398870, 1769850, 1777300), v(1777300, 2398870, 2399210), h(2399210, 1777300, 1784570),
        v(1784570, 2399210, 2399550), h(2399550, 1784570, 1785950), v(1785950, 2399550, 2399890),
        h(2399890, 1785950, 1793165), v(1793165, 2399890, 2407370), h(2407370, 1793165, 1793285)],
}


def key(line):
    p = line.strip().removeprefix("+ ").split()
    if len(p) < 7 or p[0] != "NEW" or p[2] != "(":
        return None
    x, y = int(p[3]), int(p[4])
    if p[6] != "(":
        return (p[1], x, y, p[6])
    return (p[1], x, y, x if p[7] == "*" else int(p[7]), y if p[8] == "*" else int(p[8]))


def text(s):
    if len(s) == 4:
        return f"      NEW {s[0]} ( {s[1]} {s[2]} ) {s[3]}\n"
    return f"      NEW {s[0]} ( {s[1]} {s[2]} ) ( {s[3]} {s[4]} )\n"


nets, name, live = {A: [], B: []}, None, False
with open(base / "edit.def") as f:
    for line in f:
        if line.startswith("NETS "): live = True
        elif line.startswith("END NETS"): break
        elif live and line.startswith("    - "): name = line.split()[1]
        if live and name in nets: nets[name].append(line)
out.mkdir()
with open(out / "patch.def", "w") as f:
    print("VERSION 5.8 ;\nDIVIDERCHAR \"/\" ;\nBUSBITCHARS \"[]\" ;\nDESIGN fault_v_h2c_top ;\nUNITS DISTANCE MICRONS 1000 ;\nNETS 2 ;", file=f)
    for n, lines in nets.items():
        todo, kept = set(REMOVE[n]), []
        for line in lines:
            if key(line) in todo: todo.remove(key(line))
            else: kept.append(line)
        if todo: sys.exit(f"{n}: not in base {todo}")
        # after the first ROUTED line, so the closing ';' stays last
        i = next(k for k, line in enumerate(kept) if "+ ROUTED" in line) + 1
        f.writelines(kept[:i] + [text(s) for s in ADD[n]] + kept[i:])
    print("END NETS\nEND DESIGN", file=f)
(out / "names").write_text(f"{A}\n{B}\n")
