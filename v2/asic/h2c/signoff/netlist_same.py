"""netlist_same.py <a.nl.v> <b.nl.v> [out.json]: are two flat gate netlists the same circuit, cell by cell and by name?

Cells without a signal pin (decoupling, fill, tap) may differ, everything else may not: cell type, instance name, and the
net on every signal pin, as well as ports and assignments. Two controls show that one exchanged net or one other cell type
is noticed. Used to show that the wrapper proof (equiv.json of ws3, which read the netlist of routing run h2c_r106) also
holds for the signed-off netlist of so3.
"""
import hashlib
import json
import re
import sys
from collections import Counter

POWER = {"VPWR", "VGND", "VPB", "VNB", "vccd1", "vssd1"}


def read(path):
    raw = open(path, "rb").read()
    text = re.sub(rb"//[^\n]*|/\*.*?\*/|\(\*.*?\*\)", b" ", raw, flags=re.S).decode()
    cells, other = {}, []
    for statement in text.split(";"):
        statement = statement.strip()
        m = re.match(r"(\w+)\s+(\\\S+\s|\w+)\s*\((.*)\)$", statement, re.S)
        if m and m[1] != "module":
            pins = {p: re.sub(r"\s+", " ", net).strip() for p, net in re.findall(r"\.(\w+)\s*\(((?:[^()]|\([^()]*\))*)\)", m[3])}
            name = m[2].strip()
            assert name not in cells, name
            cells[name] = m[1], tuple(sorted((p, net) for p, net in pins.items() if p not in POWER))
        elif statement and not re.match(r"(wire|supply)", statement):
            other.append(re.sub(r"\s+", " ", statement))
    return hashlib.sha256(raw).hexdigest(), cells, Counter(other)


def differences(a, b):
    left, right = ({n: c for n, c in cells.items() if c[1]} for cells in (a[1], b[1]))
    names = left.keys() | right.keys()
    return dict(cells=sum(left.get(n) != right.get(n) for n in names), other=sum(((a[2] - b[2]) + (b[2] - a[2])).values()))


def main(first, second, out=None):
    a, b = read(first), read(second)
    found = differences(a, b)
    name, (kind, pins) = next((n, c) for n, c in b[1].items() if sum(p in ("A", "B", "A1", "A2") for p, _ in c[1]) >= 2 and c[1][0][1] != c[1][1][1])
    swapped = tuple([(pins[0][0], pins[1][1]), (pins[1][0], pins[0][1]), *pins[2:]])
    controls = {k: differences(a, (b[0], b[1] | {name: c}, b[2])) for k, c in (("two nets exchanged", (kind, swapped)), ("another cell type", (kind + "x", pins)))}
    size = lambda n: dict(sha256=n[0], cells=len(n[1]), with_signal_pin=sum(bool(c[1]) for c in n[1].values()),  # noqa: E731
                          without=dict(sorted(Counter(c[0] for c in n[1].values() if not c[1]).items())))
    ok = not any(found.values()) and all(c["cells"] == 1 for c in controls.values())
    result = dict(a=size(a), b=size(b), differences=found, controls=controls, verdict="SAME" if ok else "DIFFERENT")
    text = json.dumps(result, indent=1)
    print(text)
    if out:
        open(out, "w", newline="\n").write(text + "\n")
    return not ok


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
