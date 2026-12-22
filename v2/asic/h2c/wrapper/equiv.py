"""Equivalence of the user_project_wrapper netlist with its RTL and the proved core netlist. Run in the LibreLane container.

equiv.py <core netlist> <wrapper netlist> <user_project_wrapper.v> <liberty> <out dir>
1. Structure: every logic cell of the core netlist (proved against the RTL by signoff/eqy) is in the wrapper under its name, with the same
   master, and each of its pins is on the same net once buffers and delay cells are taken as wires. That also gives the net of each core port.
   Constant core outputs may be left out; they enter part 2 as constants.
2. Shell: the other logic cells of the wrapper, with the core as a black box, against user_project_wrapper.v (yosys equiv, induction over
   the release pipe).
Controls, all of which must be found: two swapped pins in the core, two swapped LA cells, one inverted pad enable.
"""
import collections
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

HD = "sky130_fd_sc_hd__"
WIRE = re.compile(r"(buf|clkbuf|bufbuf|clkdlybuf4s\d\d|dlygate4sd\d|dlymetal6s\ds)_\d+$")
PHYSICAL = re.compile(r"(diode|decap|fill|tapvpwrvgnd|ef_decap)_\d+$")
OUT = {"X", "Y", "Q", "Q_N", "HI", "LO", "COUT", "SUM", "COUT_N", "dout0", "dout1"}


def bits(name, rng):
    if not rng:
        return [name]
    a, b = map(int, rng[1:-1].split(":"))
    return [f"{name}[{i}]" for i in range(a, b-1, -1)]


def read(text):
    """Cells {name: (master, {pin bit: net})}, ports {bit: direction}, net roots seen through buffers."""
    ports = {b: m[1] for m in re.finditer(r"^ (input|output|inout) (\[\d+:\d+\] )?(\w+);", text, re.M) for b in bits(m[3], (m[2] or "").strip())}
    cells, driver, alias = {}, {}, {}
    for m in re.finditer(r"^ (sky130_\w+) (\S+) *\((.*?)\);", text, re.M | re.S):
        master, name, pins = m[1], m[2].lstrip("\\"), {}
        assert name not in cells, name
        for k, v in re.findall(r"\.(\w+)\(\s*([^()]*?)\s*\)", m[3]):
            nets = [n.strip().lstrip("\\") for n in v.strip("{} \n").split(",")]
            for i, n in enumerate(reversed(nets)):
                pins[f"{k}[{i}]" if len(nets) > 1 else k] = n
                if k in OUT and n:
                    assert n not in driver, ("two drivers", n)
                    driver[n] = name
        cells[name] = master.removeprefix(HD), pins
    for a, b in re.findall(r"^ assign (\S+) *= *(\S+) *;", text, re.M):
        a, b = a.lstrip("\\"), b.lstrip("\\")
        assert a not in driver and a not in alias, ("two drivers", a)
        alias[a] = b
    assert len(cells) == len(re.findall(r"^ sky130_", text, re.M)) and not {p for p, d in ports.items() if d == "input"} & (set(driver) | set(alias))
    roots = {}

    def root(n):
        path = []
        while n not in roots:
            path.append(n)
            c = driver.get(n)
            up = alias.get(n) or (cells[c][1]["A"] if c and WIRE.match(cells[c][0]) else None)
            if up is None:
                roots[n] = n
                break
            assert up not in path, ("loop", n)
            n = up
        for p in path:
            roots[p] = roots[n]
        return roots[n]
    return cells, ports, driver, root


def logic(cells):
    return {n: c for n, c in cells.items() if not WIRE.match(c[0]) and not PHYSICAL.match(c[0])}


def structure(core, wrap):
    """The wrapper net of every core net, or the differences."""
    (cc, _, cdrv, croot), (wc, wports, wdrv, wroot) = core, wrap
    a, b, diff, net = logic(cc), logic(wc), [], {}
    gone = {n for n in a if n not in b}
    for n in sorted(set(a)-gone):
        if a[n][0] != b[n][0] or set(a[n][1]) != set(b[n][1]):
            diff.append(("master or pins", n))
            continue
        for p, x in a[n][1].items():
            y = b[n][1][p]
            if not x or not y:
                if x or y:
                    diff.append(("open pin", n, p))
                continue
            x, y = croot(x), wroot(y)
            if net.setdefault(x, y) != y:
                diff.append(("net", n, p, x, net[x], y))
    for n in gone:
        if not a[n][0].startswith("conb") or any(croot(x) in net for x in a[n][1].values() if x):
            diff.append(("missing", n))
    for x, y in net.items():  # nothing floats, and what drives the net in the core drives it in the wrapper
        if y not in wdrv and wports.get(y) != "input":
            diff.append(("no driver", y))
        if x in cdrv and cdrv[x] != wdrv.get(y):
            diff.append(("driver", x, cdrv[x], y, wdrv.get(y)))
    return dict(cells=len(a)-len(gone), nets=len(net), constants_left_out=len(gone)), diff, net


def shell(core, wrap, net, out):
    """core_model.v (black box with its constant outputs) and gate.v (wrapper cells around it)."""
    (cc, cports, cdrv, croot), (wc, wports, _, wroot) = core, wrap
    extra = {n: c for n, c in logic(wc).items() if n not in cc}
    index = collections.defaultdict(lambda: len(index))
    ref = lambda n: f"n[{index[n]}]"
    groups = collections.defaultdict(list)
    for p in cports:
        groups[p.split("[")[0]].append(p)
    head, body, join, model = [], [], [], []
    for name, ps in groups.items():
        rng = f"[{len(ps)-1}:0] " if "[" in ps[0] else ""
        head.append(f"{cports[ps[0]]} {rng}{name}")
        if cports[ps[0]] == "input":
            model.append(f".{name}({name})")
            join.append(f".{name}({{{', '.join(ref(net[croot(p)]) if croot(p) in net else 1*'1' + chr(39) + 'bx' for p in ps)}}})")
            continue
        inner, conns = [], []
        for p in ps:
            r = croot(p)
            c = cc[cdrv[r]]
            if c[0].startswith("conb"):
                value, = (int(k == "HI") for k, v in c[1].items() if v and croot(v) == r)
                body.append(f"assign {p} = 1'b{value};")
                inner.append("")
            else:
                inner.append(p)
            conns.append(ref(net[r]) if r in net and not c[0].startswith("conb") else "")
        wires = [f"u_{name}_{i}" for i in range(len(ps))]
        body.append(f"wire [{len(ps)-1}:0] b_{name};")
        body += [f"assign {p} = b_{name}[{len(ps)-1-i}];" for i, p in enumerate(inner) if p]
        model.append(f".{name}(b_{name})")
        join.append((name, wires, conns))
    box = ["module core_bb("+", ".join(head)+");", "endmodule"]
    text = ["(* blackbox *)", *box, "module fault_v_h2c_top("+", ".join(head)+");", *body, "core_bb bb ("+", ".join(model)+");", "endmodule"]
    (out/"core_model.v").write_text("\n".join(text)+"\n")
    names, gate, ends = [], [], []
    wg = collections.defaultdict(list)
    for p in wports:
        wg[p.split("[")[0]].append(p)
    for name, ps in wg.items():
        names.append(f"{wports[ps[0]]} "+(f"[{len(ps)-1}:0] " if "[" in ps[0] else "")+name)
        for p in ps:
            if wports[p] == "input":
                ends.append(f"assign {ref(p)} = {p};")
            elif wports[p] == "output":
                ends.append(f"assign {p} = {ref(wroot(p))};")
    pins = []
    for j in join:
        if isinstance(j, str):
            pins.append(j)
            continue
        name, wires, conns = j
        gate += [f"wire {w};" for w in wires]+[f"assign {c} = {w};" for w, c in zip(wires, conns) if c]
        pins.append(f".{name}({{{', '.join(wires)}}})")
    gate.append("fault_v_h2c_top u_h2 ("+", ".join(pins)+");")
    gate.append("wire [3:0] release_pipe;")
    for n, (master, conn) in sorted(extra.items()):
        flop = re.fullmatch(r"wrap_release_(\d)", n)
        gate.append(f"{HD}{master} {n} ("+", ".join(
            f".{p}({'release_pipe['+flop[1]+']' if flop and p == 'Q' else ref(wroot(v))})" for p, v in conn.items() if v)+");")
        if flop:
            gate.append(f"assign {ref(conn['Q'])} = release_pipe[{flop[1]}];")
    text = ["module user_project_wrapper("+", ".join(names)+");", f"wire [{len(index)-1}:0] n;", *ends, *gate, "endmodule"]
    return "\n".join(text)+"\n", len(extra)


def prove(tag, gate, rtl, lib, out):
    (out/f"{tag}.v").write_text(gate)
    prep = "proc\nflatten\nasync2sync\nopt_clean\nexpose -evert t:core_bb\nsplitnets -ports\nopt_clean\n"
    (out/f"{tag}.ys").write_text(f"""read_verilog -DMPRJ_IO_PADS=38 {rtl} {out}/core_model.v
hierarchy -check -top user_project_wrapper
{prep}rename user_project_wrapper gold
design -stash gold
read_liberty -ignore_miss_func -ignore_miss_dir {lib}
read_verilog {out}/{tag}.v {out}/core_model.v
hierarchy -check -top user_project_wrapper
{prep}rename user_project_wrapper gate
design -stash gate
design -copy-from gold gold
design -copy-from gate gate
equiv_make gold gate equiv
hierarchy -top equiv
opt_clean
equiv_simple
equiv_induct
equiv_status -assert
""")
    r = subprocess.run(["yosys", "-Q", "-T", "-l", str(out/f"{tag}.log"), str(out/f"{tag}.ys")], capture_output=True, text=True)
    log = (out/f"{tag}.log").read_text()
    m = re.findall(r"Of those cells (\d+) are proven and (\d+) are unproven", log)
    return dict(returncode=r.returncode, proven=int(m[-1][0]) if m else None, unproven=int(m[-1][1]) if m else None)


def main():
    core_nl, wrap_nl, rtl, lib, out = map(Path, sys.argv[1:6])
    texts = core_nl.read_text(), wrap_nl.read_text()
    core, wrap = map(read, texts)
    counts, diff, net = structure(core, wrap)
    result = dict(core=dict(path=str(core_nl), sha256=hashlib.sha256(core_nl.read_bytes()).hexdigest()),
                  wrapper=dict(path=str(wrap_nl), sha256=hashlib.sha256(wrap_nl.read_bytes()).hexdigest()),
                  rtl_sha256=hashlib.sha256(rtl.read_bytes().replace(b"\r\n", b"\n")).hexdigest(), structure=dict(counts, differences=len(diff), first=diff[:10]))
    if diff:
        result["verdict"] = "FAIL"
    else:
        gate, extra = shell(core, wrap, net, out)
        good = prove("gate", gate, rtl, lib, out)
        # controls
        cells = {n: c for n, c in logic(core[0]).items() if c[0].startswith("nand2_") and n in wrap[0]}
        victim = next(n for n in sorted(cells) if core[3](cells[n][1]["A"]) != core[3](cells[n][1]["B"]))
        pins = wrap[0][victim][1]
        pins["A"], pins["B"] = pins["B"], pins["A"]
        _, caught, _ = structure(core, wrap)
        pins["A"], pins["B"] = pins["B"], pins["A"]
        la = re.search(r"wrap_la_0 \(\.A\((n\[\d+\])\)", gate)[1], re.search(r"wrap_la_1 \(\.A\((n\[\d+\])\)", gate)[1]
        swapped = gate.replace(f"wrap_la_0 (.A({la[0]})", f"wrap_la_0 (.A({la[1]})").replace(f"wrap_la_1 (.A({la[1]})", f"wrap_la_1 (.A({la[0]})")
        oeb = re.search(r"assign io_oeb\[5\] = (n\[\d+\]);", gate)[0]
        inverted = gate.replace(oeb, oeb.replace("= ", "= ~"))
        assert swapped != gate and inverted != gate
        bad = {t: prove(t, g, rtl, lib, out) for t, g in (("bad_la", swapped), ("bad_oeb", inverted))}
        controls = dict(core_pins_swapped=dict(cell=victim, differences=len(caught)), **bad)
        found = len(caught) > 0 and all(b["returncode"] and b["unproven"] for b in bad.values())
        ok = good["returncode"] == 0 and good["unproven"] == 0 and good["proven"]
        result.update(shell=dict(cells=extra, **good), controls=controls, controls_detected=found, verdict="PROVED" if ok and found else "FAIL")
    (out/"equiv.json").write_text(json.dumps(result, indent=1)+"\n")
    print(json.dumps(result, indent=1))
    raise SystemExit(result["verdict"] != "PROVED")


if __name__ == "__main__":
    main()
