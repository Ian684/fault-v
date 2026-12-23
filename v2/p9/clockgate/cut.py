"""Combinational view of a flat sky130 netlist for the proof: python3 cut.py <plain.v> <gated.v> <out dir> <lib>
Every flop and SRAM is cut: Q and SRAM outputs become inputs, D, set pins, SRAM inputs and ports become outputs. A flop behind a
sky130_fd_sc_hd__dlclkp cell gets D' = GATE ? D : Q, which is what that cell does: its latch holds GATE while the clock is high.
Flops are matched by the name of their Q net. All flops of the plain netlist must exist in the gated one; flops that only the gated
one has become free inputs, so an output that depends on one of them cannot be proved. gated_bad_cut.blif: one gate takes a wrong enable."""
import itertools, re, sys
from pathlib import Path
CELL = re.compile(r"^ (sky130_\w+) (\\\S+ |\w+) *\((.*?)\);", re.M | re.S)
PIN = re.compile(r"\.(\w+)\s*\((\{[^}]*\}|[^()]*)\)")


def functions(lib):
    """Truth tables of the combinational cells, from the `function` strings of the liberty file."""
    out = {}
    for m in re.finditer(r'\bcell \(\s*"?(sky130_fd_sc_hd__\w+)"?\s*\) *\{(.*?)(?=\bcell \(|\Z)', Path(lib).read_text(), re.S):
        if re.search(r"\b(ff|latch|statetable) ?\(", m[2]): continue
        f = {}
        for q in re.finditer(r'\bpin \(\s*"?(\w+)"?\s*\) *\{(.*?)(?=\bpin \(|\Z)', m[2], re.S):
            e = re.search(r'\bfunction : "([^"]*)"', q[2])
            if not e: continue
            args = sorted(set(re.findall(r"[A-Z]\w*", e[1])))
            val = lambda bitsv: eval_(e[1], dict(zip(args, bitsv)))
            f[q[1]] = (args, [("".join(map(str, v)) + " 1").strip() for v in itertools.product((0, 1), repeat=len(args)) if val(v)])
        out[m[1]] = f
    return out


def eval_(text, env):
    """! binds tightest, then &, then |; parentheses as written."""
    s = re.sub(r"[A-Z]\w*", lambda m: "T" if env[m[0]] else "F", text).replace(" ", "")
    s = s.replace("T", "(True)").replace("F", "(False)").replace("!", " not ").replace("&", " and ").replace("|", " or ").replace("^", " != ")
    return {"0": False, "1": True}[s] if s in "01" else bool(eval(s))


def bits(arg):
    return [re.sub(r"\s+", " ", w).strip() for w in arg.strip().strip("{}").split(",")]


def load(path):
    t = Path(path).read_text()
    ports = {}
    for d, r, names in re.findall(r"^ (input|output) (\[\d+:0\] )?([^;]+);", t, re.M):
        n = int(r[1:-4]) + 1 if r else 0
        for p in names.split(","):
            p = p.strip(); ports.update({(f"{p}[{i}]" if n else p): d for i in range(n or 1)})
    comb, ff, icg, ram = [], {}, {}, []
    for m in CELL.finditer(t):
        kind, inst, pins = m[1], m[2].strip(), {k: bits(v) for k, v in PIN.findall(m[3])}
        if "sram" in kind: ram.append((inst, pins))
        elif "__dlclkp" in kind: icg[pins["GCLK"][0]] = pins
        elif re.search(r"__(df|edf|sdf|dl)", kind): ff[pins["Q"][0]] = (kind, pins)
        else: comb.append((kind, inst, pins))
    for x, y in re.findall(r"^ assign ([^=]+?) *= *([^;]+?) *;", t, re.M):
        assert "{" not in x + y and "'" not in y, (x, y)
        comb.append(("wire", "", {"X": [x.strip()], "A": [y.strip()]}))
    return ports, comb, ff, icg, ram


def emit(path, design, plain, extra, swap=None):
    ports, comb, ff, icg, ram = design
    ins = [("PI " + p, p) for p, d in sorted(ports.items()) if d == "input" and p != "clk"] + [("Q " + q, q) for q in sorted(plain)]
    outs = [("PO " + p, p) for p, d in sorted(ports.items()) if d == "output"]
    muxes, n = {}, 0
    for q in extra: ins.append(("X " + q, q if q in ff else None))
    for q in sorted(plain):
        kind, p = ff[q]; d = p["D"][0]
        if p["CLK"][0] != "clk":
            g = icg[p["CLK"][0]]; assert g["CLK"] == ["clk"], g
            en = swap[1] if swap and swap[0] == p["CLK"][0] else g["GATE"][0]
            muxes[f"ug_{n}"] = (d, q, en); d = f"ug_{n}"; n += 1
        outs.append(("D " + q, d))
        for k in ("SET_B", "RESET_B"):
            if k in p: outs.append((k + " " + q, p[k][0]))
    for inst, p in sorted(ram):
        for k in sorted(p):
            if k.startswith("clk"): assert p[k] == ["clk"]; continue
            for i, w in enumerate(p[k]): (ins if k.startswith("dout") else outs).append((f"RAM {inst} {k} {i}", w))
    names = lambda s: s.replace("\\", "").strip()
    text = [".model cut", ".inputs " + " ".join(f"I{i}" for i in range(len(ins))), ".outputs " + " ".join(f"O{i}" for i in range(len(outs)))]
    buf = lambda x, y: [f".names {x} {y}", "1 1"]
    driven = set()
    for i, (_, w) in enumerate(ins):
        if w: text += buf(f"I{i}", names(w)); driven.add(names(w))
    for y, (d, q, s) in muxes.items():
        text += [f".names {names(s)} {names(d)} {names(q)} {y}", "11- 1", "0-1 1"]; driven.add(y)
    for kind, _, p in comb:
        for out, (args, rows) in LIB[kind].items():
            if out in p:
                text += [".names " + " ".join([*(names(p[a][0]) for a in args), names(p[out][0])])] + rows; driven.add(names(p[out][0]))
    used = {names(p[a][0]) for k, _, p in comb for args, _ in LIB[k].values() for a in args} | {names(w) for _, w in outs}
    assert used <= driven, ("nets without a driver", sorted(used - driven)[:8], len(used - driven))
    for i, (_, w) in enumerate(outs): text += buf(names(w), f"O{i}")
    Path(path).write_text("\n".join(text + [".end"]) + "\n")
    return [a for a, _ in ins], [a for a, _ in outs]


LIB = dict(functions(sys.argv[4]), wire={"X": (["A"], ["1 1"])})
assert eval_("(A&!B) | (!A&B)", dict(A=1, B=0)) and not eval_("!A&B", dict(A=1, B=1))
a, b, out = load(sys.argv[1]), load(sys.argv[2]), Path(sys.argv[3])
# Flops without a name in the RTL (_123_): both netlists come from the same steps, so they pair in order. A wrong pair fails the proof.
pa, pb = (sorted(q for q in d[2] if re.fullmatch(r"_\d+_", q)) for d in (a, b))
assert len(pa) == len(pb), (len(pa), len(pb))
for d, names in ((a, pa), (b, pb)):
    new = {q: f"anon_{i}" for i, q in enumerate(names)}
    swap = lambda p: {k: [new.get(w, w) for w in v] for k, v in p.items()}
    d[1][:] = [(k, i, swap(p)) for k, i, p in d[1]]
    for store in (d[2], d[3]):
        for q in list(store):
            v = store.pop(q); store[new.get(q, q)] = (v[0], swap(v[1])) if isinstance(v, tuple) else swap(v)
    d[4][:] = [(i, swap(p)) for i, p in d[4]]
missing = sorted(a[2].keys() - b[2].keys()); extra = sorted(b[2].keys() - a[2].keys())
assert not missing, ("plain flops without a partner", len(missing), missing[:8])
pa = emit(out / "plain_cut.blif", a, a[2], extra); pb = emit(out / "gated_cut.blif", b, a[2], extra)
assert pa == pb and not a[3], [x for x in zip(*pa) if 0][:3]
if not b[3]:  # two plain netlists: the control swaps the D inputs of two flops
    q0, q1 = [q for q in sorted(a[2]) if "bus_" in q][:2]; f = {**b[2]}
    f[q0], f[q1] = (b[2][q0][0], {**b[2][q0][1], "D": b[2][q1][1]["D"]}), (b[2][q1][0], {**b[2][q1][1], "D": b[2][q0][1]["D"]})
    emit(out / "gated_bad_cut.blif", (b[0], b[1], f, b[3], b[4]), a[2], extra)
gates = sorted(b[3]) or [None]
if b[3]: g0, g1 = gates[0], next(g for g in gates if b[3][g]["GATE"] != b[3][gates[0]]["GATE"])
if b[3]: emit(out / "gated_bad_cut.blif", b, a[2], extra, (g0, b[3][g1]["GATE"][0]))
gated = sum(p["CLK"][0] != "clk" for _, p in b[2].values())
(out / "names.txt").write_text("\n".join(pa[1]) + "\n")
print(f"flops {len(a[2])} matched ({len(pa[0]) and sum(q.startswith('anon_') for q in a[2])} without a name), {len(extra)} only in the gated netlist {extra[:4]}, gated {gated}, gating cells {len(b[3])}, inputs {len(pa[0])}, outputs {len(pa[1])}")
