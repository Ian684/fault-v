"""H2 register correspondence and one-output combinational miters."""
from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import json
import re
import subprocess
import sys
import time

TOP = "fault_v_asic_top"
TARGET = "_123817_"
RENAME = "_127238_"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def dump(name, data):
    Path(name).write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


# Explicit hypotheses for private memory read registers in the pinned s1.
PRIVATE = {}
for memory, port, width, instance in [
    ("u_seq.l_as", 0, 3, 127236), ("u_seq.l_kind", 0, 3, 127233),
    ("u_seq.hi", 3, 3, 127230), ("u_seq.r_cap", 0, 3, 126786),
    ("u_cpu.u_regfile.regs", 1, 5, 123737), ("u_seq.r_words", 1, 3, 123734),
    ("u_seq.u_eng.q_addr", 0, 3, 123731), ("u_seq.hi", 2, 3, 123728),
]:
    for i in range(width):
        PRIVATE[f"_{instance+i}_"] = f"$\\u_soc.{memory}$rdreg[{port}]$q[{i}]"


def bits(name, wire):
    seq = wire["bits"]
    for i, bit in enumerate(seq):
        index = wire.get("offset", 0) + (len(seq)-1-i if wire.get("upto") else i)
        yield (name if len(seq) == 1 else f"{name}[{index}]"), bit


class Circuit:
    def __init__(self, mod):
        self.inputs, self.outputs, self.ff, self.logic = {}, {}, {}, {}
        self.names = defaultdict(set)
        self.instances = {}
        self.signature = {}
        for name, port in mod["ports"].items():
            direction = port["direction"]
            require(direction in ("input", "output"), name)
            self.signature[name] = (direction, len(port["bits"]), port.get("offset", 0), port.get("upto", 0))
            dest = self.inputs if direction == "input" else self.outputs
            for key, bit in bits(name, port):
                require(key not in dest, key)
                dest[key] = bit
        for name, wire in mod["netnames"].items():
            require("init" not in wire.get("attributes", {}), "initial state " + name)
            if not wire["hide_name"] or name in PRIVATE.values():
                for key, bit in bits(name, wire):
                    self.names[bit].add(key)
        driven = set()
        for bit in self.inputs.values():
            require(type(bit) is int and bit not in driven, "input alias")
            driven.add(bit)
        for cell, obj in mod["cells"].items():
            kind = obj["type"]
            if kind == "$scopeinfo":
                continue
            pins = {}
            for pin, conn in obj["connections"].items():
                pins[pin], = conn
            if kind in ("$_AND_", "$_NOT_", "$_BUF_"):
                require(set(pins) == set("ABY" if kind == "$_AND_" else "AY"), cell)
                y = pins["Y"]
                self.logic[y] = (kind, pins)
            else:
                require(kind in ("$_DFF_P_", "$_DFF_PN1_"), f"unsupported {cell} {kind}")
                require(set(pins) == set("QDC" if kind == "$_DFF_P_" else "QDCR"), cell)
                y = pins["Q"]
                self.ff[y] = (cell, pins)
                match = re.search(r"\$flatten\\(\w+)\.", cell)
                self.instances[y] = match[1] if match else cell
            require(type(y) is int and y not in driven, "multiple drivers " + cell)
            driven.add(y)

    def label(self, q):
        return self.ff[q][0] + " " + ",".join(sorted(self.names[q]))

    def control(self, q):
        p = self.ff[q][1]
        return (p["C"] == self.inputs.get("clk"), "R" in p,
                "R" not in p or p["R"] == self.inputs.get("reset_n"))


def pair(a, b):
    index = defaultdict(set)
    for q in a.ff:
        for name in a.names[q]:
            index[name].add(q)
    candidates = {}
    for r in b.ff:
        private = PRIVATE.get(b.instances[r])
        names = {private} if private else b.names[r]
        hits = set().union(*(index[n] for n in names))
        if len(hits) == 1:
            candidates[r] = hits.pop()
    uses = Counter(candidates.values())
    pairs = {}
    with open("mapping.tsv", "w") as f:
        print("name", "gold", "gate", "reset_value", "reset", "clock", sep="\t", file=f)
        for r, q in candidates.items():
            clk, reset, valid = a.control(q)
            if uses[q] != 1 or not clk or not valid or a.control(q) != b.control(r):
                continue
            name = PRIVATE.get(b.instances[r]) or min(a.names[q] & b.names[r])
            pairs[q] = (r, name)
            print(name, a.label(q), b.label(r), "1" if reset else "-",
                  "!reset_n" if reset else "-", "posedge clk", sep="\t", file=f)
    for side, circuit, matched in [("gold", a, pairs.keys()), ("gate", b, {v[0] for v in pairs.values()})]:
        Path(f"unmatched_{side}.txt").write_text("".join(
            circuit.label(q) + "\n" for q in sorted(circuit.ff.keys() - matched)))
    return pairs


class AIG:
    """Signed literals, node 1 is true. Hash-cons only exact ANDs."""
    def __init__(self):
        self.nodes = {1: True}
        self.cache = {}

    def input(self, name):
        n = len(self.nodes)+1
        self.nodes[n] = name
        return n

    def both(self, x, y):
        if x == y or y == 1:
            return x
        if x == 1:
            return y
        if x == -y or -1 in (x, y):
            return -1
        key = tuple(sorted((x, y)))
        if key not in self.cache:
            n = len(self.nodes)+1
            self.nodes[n] = key
            self.cache[key] = n
        return self.cache[key]

    def xor(self, x, y):
        return self.both(-self.both(x, y), -self.both(-x, -y))

    def evaluate(self, circuit, free):
        values = {"0": -1, "1": 1, **free}

        def visit(bit):
            if bit not in values:
                kind, p = circuit.logic[bit]
                x = visit(p["A"])
                if kind == "$_AND_":
                    x = self.both(x, visit(p["B"]))
                values[bit] = -x if kind == "$_NOT_" else x
            return values[bit]

        return visit

    def cone(self, root):
        seen, stack = set(), [abs(root)]
        while stack:
            n = stack.pop()
            if n in seen:
                continue
            seen.add(n)
            if isinstance(self.nodes[n], tuple):
                stack.extend(map(abs, self.nodes[n]))
        return sorted(seen)

    def blif(self, root, cone):
        inputs = [n for n in cone if isinstance(self.nodes[n], str)]
        with open("cone.blif", "w") as f:
            print(".model m\n.inputs", *inputs, file=f)
            print(".outputs mismatch", file=f)
            for n in cone:
                if isinstance(self.nodes[n], tuple):
                    x, y = self.nodes[n]
                    print(".names", abs(x), abs(y), n, file=f)
                    print(f"{int(x>0)}{int(y>0)} 1", file=f)
            print(f".names {abs(root)} mismatch\n{int(root>0)} 1\n.end", file=f)
        return inputs

    def witness(self, root, cone, inputs, vector):
        require(len(vector) == len(inputs) and set(vector) <= set("01"), "invalid cex")
        values = {1: True, **dict(zip(inputs, map(int, vector)))}

        def val(x):
            return bool(values[abs(x)]) == (x > 0)

        for n in cone:
            if n not in values:
                x, y = self.nodes[n]
                values[n] = val(x) and val(y)
        require(val(root), "cex replay failed")
        return {self.nodes[n]: values[n] for n in inputs}

def prove(graph, root, tag, limits=(10, 90)):
    if abs(root) == 1:
        if root == 1:
            dump(tag + ".json", {})
            return "FAIL", "constant"
        return "PROVED", "structural"
    cone = graph.cone(root)
    inputs = graph.blif(root, cone)
    for mode, seconds in zip(("strash", "strash; dch; fraig"), limits):
        Path("vector").unlink(missing_ok=True)
        cmd = f"read_blif cone.blif; {mode}; sat -C 0; write_cex vector"
        try:
            run = subprocess.run(["yosys-abc", "-c", cmd], timeout=seconds,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        except subprocess.TimeoutExpired:
            continue
        with open("abc.log", "a") as log:
            print(tag, run.stdout, file=log)
        require(run.returncode == 0, tag + " ABC error")
        verdict, = re.findall(r"^(UNSATISFIABLE|SATISFIABLE|UNDECIDED)\b", run.stdout, re.M)
        if verdict == "UNSATISFIABLE":
            return "PROVED", mode
        if verdict == "SATISFIABLE":
            vector = Path("vector").read_text().strip()
            dump(tag + ".json", graph.witness(root, cone, inputs, vector))
            return "FAIL", mode
    return "TIMEOUT", "both"


def compare(a, b, control=False, expected=None):
    pairs = pair(a, b)
    counts = dict(matched=len(pairs), unmatched_gold=len(a.ff)-len(pairs),
                  unmatched_gate=len(b.ff)-len(pairs), status="OPEN")
    dump("counts.json", counts)
    require(a.signature == b.signature, "different interfaces")
    if len(pairs) != len(a.ff) or len(pairs) != len(b.ff):
        return False
    require(pairs and (expected is None or len(pairs) == expected), "unexpected register count")
    g = AIG()
    left, right = {}, {}
    for name, bit in a.inputs.items():
        left[bit] = right[b.inputs[name]] = g.input("PI " + name)
    for q, (r, name) in pairs.items():
        left[q] = right[r] = g.input("Q " + name)
    gold, gate = g.evaluate(a, left), g.evaluate(b, right)
    jobs = []
    for q, (r, name) in pairs.items():
        if control and b.instances[r] != TARGET:
            continue
        x, y = gold(a.ff[q][1]["D"]), gate(b.ff[r][1]["D"])
        jobs.append(("D " + name, x, y))
    if control:
        require(len(jobs) == 1 and jobs[0][0] == "D boot_error", "wrong control")
    else:
        for name, bit in a.outputs.items():
            jobs.append(("OUT " + name, gold(bit), gate(b.outputs[name])))
    totals = Counter(PROVED=0, FAIL=0, TIMEOUT=0)
    counts["groups"] = len(jobs)
    with open("results.tsv", "w", buffering=1) as table:
        print("id\toutput\tresult\tmethod\tgold_nodes\tgate_nodes\tmiter_nodes\tseconds\tcex\tmultiplier_path", file=table)
        for i, (name, x, y) in enumerate(jobs):
            mult = bool(re.search(r"\.mul_p[12]|\.u_eng\.(prod[12]|mag2|rmag3)|\.u_custom\.", name))
            start = time.monotonic()
            root = g.xor(x, y)
            tag = f"cex{i:05d}"
            result, method = prove(g, root, tag)
            totals[result] += 1
            print(i, name, result, method, *(len(g.cone(n)) for n in (x, y, root)),
                  round(time.monotonic()-start, 3), tag+".json" if result == "FAIL" else "-",
                  int(mult), file=table, sep="\t")
            if i % 100 == 0:
                dump("counts.json", {**counts, **totals})
                print(i, totals)
    counts.update(totals)
    passed = totals["PROVED"] == len(jobs)
    if control:
        # Independent second experiment. Never prove through an unmatched Q.
        r, = [r for r in b.ff if b.instances[r] == RENAME]
        q, = [q for q in pairs if pairs[q][0] == r]
        Path("mapping.tsv").rename("before_rename.tsv")
        b.instances[r] = "renamed_control"
        b.ff[r] = ("renamed_control", b.ff[r][1])
        after = pair(a, b)
        passed = totals["FAIL"] == 1 and after == {k: v for k, v in pairs.items() if k != q}
        counts.update(matched=len(after), unmatched_gold=len(a.ff)-len(after),
                      unmatched_gate=len(b.ff)-len(after))
    if passed:
        counts["status"] = "CONTROL_DETECTED" if control else "PROVED"
    dump("counts.json", counts)
    return passed


def prepare(side, script, top=TOP):
    script += f"""
opt_clean
check -assert
dffunmap
aigmap
check -assert
write_json {side}.json
"""
    Path(side+".ys").write_text(script)
    subprocess.run(["yosys", "-ql", side+".log", side+".ys"], check=True)
    return Circuit(json.loads(Path(side+".json").read_text())["modules"][top])


def flip_driver(raw):
    old = "sky130_fd_sc_hd__buf_1 _100780_ (\n    .A(_043356_),\n    .X(_004519_)"
    require(raw.count(old) == 1, "boot_error driver")
    return raw.replace(old, old.replace("__buf_", "__inv_").replace(".X(", ".Y("))


def main(case):
    require(case in ("rc_cec", "rc_cec_bad"), case)
    design = Path("/work/design_h2")
    step = design / "runs/s1/06-yosys-synthesis"
    config = step / "config.json"
    cfg = json.loads(config.read_text())
    manifest = design / "source_identity_s1.sha256"
    lib = Path(cfg["PDK_ROOT"]) / "sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
    net = step / "fault_v_asic_top.nl.v"
    bb = design / "macros/blackbox.v"
    files = list(map(Path, cfg["VERILOG_FILES"]))
    slang = next(Path("/nix/store").glob("*-yosys-slang/share/yosys/plugins/slang.so"))
    hashes = {str(p): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in [config, manifest, lib, net, slang, step/"AREA_0.abc", *files]}
    dump("inputs.json", hashes)
    require(hashes[str(config)] == "9e450654285b5de16736704e0e42996eebfaae87215fee38100697a6ef8a2230"
            and hashes[str(net)] == "dc2ab44da7565bd1b60c5c2bc8c0e4c084214f26c530e48b38e83451aed28ffa"
            and hashes[str(lib)] == "8e78e14442062dba34d414fca6490b2f6b96038d4510d1438ca44fee31487135",
            "s1 pin mismatch")
    identity = {design/path: sha for sha, path in map(str.split, manifest.read_text().splitlines())}
    require(len(set(files)) == len(files) == 32 and bb in files, "file list")
    sources = []
    for p in files:
        require(identity[p] == hashes[str(p)], str(p))
        if p == bb:
            sources.append(p)
        else:
            local = Path("/rtl") / p.relative_to(design/"rtl")
            data = local.read_bytes().replace(b"\r\n", b"\n")
            hashes[str(local)] = hashlib.sha256(local.read_bytes()).hexdigest()
            require(data == p.read_bytes().replace(b"\r\n", b"\n"), str(local))
            sources.append(local)
    dump("inputs.json", hashes)
    expose = "select -assert-count 18 t:sky130_sram*\nexpose -evert t:sky130_sram*\n"
    gold = prepare("gold", f"""plugin -i {slang}
read_slang --top {TOP} -DPDK_sky130A -DSCL_sky130_fd_sc_hd -D__librelane__ -D__pnr__ {' '.join(map(str, sources))}
synth -flatten -noabc -top {TOP}
{expose}splitnets
setundef -zero
""")
    if case == "rc_cec_bad":
        raw = flip_driver(net.read_text())
        net = Path("flipped.v")
        net.write_text(raw)
    gate = prepare("gate", f"""read_liberty -ignore_miss_func -ignore_miss_dir {lib}
read_verilog {bb} {net}
hierarchy -check -top {TOP}
{expose}flatten
""")
    return compare(gold, gate, case == "rc_cec_bad", 7292)


if __name__ == "__main__":
    dump("counts.json", {"status": "SETUP"})
    sys.exit(0 if main(sys.argv[1]) else 1)
