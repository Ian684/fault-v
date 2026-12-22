"""Scan-off equivalence of a scan netlist with the netlist it was made from (WSL or any Python 3).

scan_off_equiv.py <synthesized netlist> <scan netlist> <liberty> <out dir>      env GIT_COMMIT, GIT_DIRTY
Structure instead of a solver: every cell of the first netlist is in the second under its name; each of its input pins and every output port
has the same driver; the master is the same, or a flop became its scan version, whose liberty next state with SCE = 0 is that of the plain
flop (clock, set and reset alike), with SCE on the one scan enable port. The second netlist has no other cells. With scan_enable = 0 both
are then the same circuit. Controls, all of which must be found: two swapped D nets, a changed gate, one scan enable pin moved to a data net.
"""
import collections
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import sys
import time

net, scan, lib, out = map(Path, sys.argv[1:5])


def clean(x):
    x = re.sub(r"[\\\s]", "", x)
    return {"1'h0": "1'b0", "1'h1": "1'b1"}.get(x, x)


def read(text):
    """cells {name: (master, {pin bit: net})}, ports {bit: direction}, driver id of a net"""
    ports, cells, driver, alias = {}, {}, {}, {}
    for d, r, n in re.findall(r"^\s*(input|output)\s+(?:wire\s+)?(\[\d+:\d+\])?\s*(\S+?)\s*;", text, re.M):
        a, b = map(int, r[1:-1].split(":")) if r else (0, 0)
        for i in range(min(a, b), max(a, b)+1):
            ports[f"{clean(n)}[{i}]" if r else clean(n)] = d
    for master, name, body in re.findall(r"^\s*(sky130_\w+)\s+(\S+)\s*\((.*?)\);", text, re.M | re.S):
        pins = {}
        for p, v in re.findall(r"\.(\w+)\s*\(\s*([^()]*?)\s*\)", body):
            nets = [clean(x) for x in v.strip("{} \n").split(",")]
            for i, x in enumerate(reversed(nets)):
                pins[f"{p}[{i}]" if len(nets) > 1 else p] = x
        assert clean(name) not in cells, name
        cells[clean(name)] = master, pins
    assert len(cells) == len(re.findall(r"^\s*sky130_\w+\s+\S+\s*\(", text, re.M))
    for a, b in re.findall(r"^\s*assign\s+(.+?)\s*=\s*(.+?)\s*;", text, re.M):
        assert "{" not in a+b and ":" not in a+b, (a, b)
        alias[clean(a)] = clean(b)
    for name, (master, pins) in cells.items():
        for p, x in pins.items():
            if is_out(master, p) and x:
                assert x not in driver and x not in alias and ports.get(x) != "input", ("two drivers", x)
                driver[x] = f"{name}/{p}"

    def source(x):
        for _ in range(100):
            if x in alias:
                x = alias[x]
        return driver.get(x) or (f"port {x}" if ports.get(x) == "input" else x if x.startswith("1'b") else f"undriven {x}" if x else "open")
    return cells, ports, source


def is_out(master, pin):
    return pin.startswith("dout") if "sram" in master else pin in outputs[master]


text, outputs, flop = lib.read_text(), {}, {}
parts = re.split(r"\n\s*cell\s*\(\s*\"?(\w+)\"?\s*\)\s*\{", text)
for name, body in zip(parts[1::2], parts[2::2]):
    pins = re.split(r"\n\s*pin\s*\(\s*\"?(\w+)\"?\s*\)\s*\{", body.split("test_cell")[0])
    outputs[name] = {p for p, b in zip(pins[1::2], pins[2::2]) if re.search(r"direction\s*:\s*\"?output", b)}
    m = re.search(r"\n\s*ff\s*\(.*?\)\s*\{(.*?)\}", body, re.S)
    if m:
        flop[name] = {k: re.search(rf"{k}\s*:\s*\"(.*?)\"", m[1])[1].replace(" ", "") if re.search(rf"{k}\s*:", m[1]) else None for k in ("clocked_on", "next_state", "preset", "clear")}


def same_flop(a, b):
    """b with SCE = 0 is a"""
    f, g = flop[a], flop[b]
    if any(f[k] != g[k] for k in ("clocked_on", "preset", "clear")):
        return False
    ev = lambda s, v: bool(eval(re.sub(r"\w+", lambda m: str(v[m[0]]), s).replace("!", " not ").replace("&", " and ").replace("|", " or ")))
    return all(ev(f["next_state"], dict(D=d)) == ev(g["next_state"], dict(D=d, SCD=s, SCE=0)) for d, s in itertools.product((0, 1), repeat=2))


def compare(a, b):
    ca, pa, sa = a
    cb, pb, sb = b
    bad, kinds = [], collections.Counter()
    extra = sorted(set(pb)-set(pa))
    if set(pa)-set(pb) or any(not re.fullmatch(r"scan_(enable|in|out)_\d+", p) for p in extra) or [p for p in extra if "enable" in p] != ["scan_enable_0"]:
        bad.append(("ports", extra))
    bad += [("cell only in one netlist", n) for n in sorted(set(ca) ^ set(cb))]
    for n in set(ca) & set(cb):
        (ma, pa_), (mb, pb_) = ca[n], cb[n]
        scanned = ma != mb
        if scanned and not (ma in flop and mb in flop and same_flop(ma, mb)):
            bad.append(("master", n, ma, mb))
            continue
        kinds["scan flops" if scanned else "flops unchanged" if ma in flop else "SRAM macros" if "sram" in ma else "logic cells"] += 1
        for p in set(pa_) | set(pb_):
            if p in ("SCD", "SCE") and scanned:
                if p == "SCE" and sb(pb_[p]) != "port scan_enable_0":
                    bad.append(("scan enable", n, sb(pb_[p])))
                continue
            if is_out(ma, p):
                continue  # outputs are compared through the pins and ports they drive
            kinds["input pins"] += 1
            if sa(pa_.get(p, "")) != sb(pb_.get(p, "")):
                bad.append(("driver", n, p, sa(pa_.get(p, "")), sb(pb_.get(p, ""))))
    for p, d in pa.items():
        if d == "output":
            kinds["output ports"] += 1
            if sa(p) != sb(p):
                bad.append(("output port", p, sa(p), sb(p)))
    return bad, dict(kinds)


A, B = net.read_text(), scan.read_text()
first = read(A)
bad, counts = compare(first, read(B))


def control(change):
    cells, ports, _ = b = read(B)
    names = sorted(n for n, (m, _) in cells.items() if m in flop)
    change(cells, names)
    return len(compare(first, b)[0])


def swap(cells, names):
    x, y = (cells[n][1] for n in (names[10], names[-10]))
    x["D"], y["D"] = y["D"], x["D"]


def gate(cells, names):
    n = next(n for n in sorted(cells) if cells[n][0].startswith("sky130_fd_sc_hd__nand2_"))
    cells[n] = cells[n][0].replace("nand2", "nor2"), cells[n][1]


def enable(cells, names):
    cells[names[20]][1]["SCE"] = cells[names[21]][1]["Q"]


controls = dict(swapped_D_nets=control(swap), nand2_to_nor2=control(gate), scan_enable_on_data_net=control(enable))
ok = not bad and all(controls.values()) and counts.get("scan flops", 0) > 0 and not counts.get("flops unchanged")
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
out.mkdir(parents=True)
result = dict(verdict="PROVED" if ok else "FAIL", method="structural identity, scan flops reduced by their liberty next state with SCE = 0", counts=counts,
              differences=len(bad), first_differences=[list(map(str, x)) for x in bad[:20]], controls_differences_found=controls)
(out/"equiv.json").write_text(json.dumps(result, indent=1)+"\n")
(out/"meta.json").write_text(json.dumps(dict(run=out.name, evidence="formal (structure), SYNTH netlists", utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), commit=os.environ.get("GIT_COMMIT"),
                             dirty=os.environ.get("GIT_DIRTY"), command=sys.argv, hashes={str(p): sha(p) for p in (net, scan, lib, Path(__file__))}), indent=1)+"\n")
print(json.dumps(result, indent=1))
raise SystemExit(not ok)
