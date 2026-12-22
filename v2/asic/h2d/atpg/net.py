"""Scan netlist to the gate network of atpg.cpp, one node per cell pin.

net.py <scan netlist> <liberty> <out.net> <out.json> [ram=open|x]
Full scan, capture cycle (scan_enable 0): flop outputs are free inputs, flop D pins are observed. SRAM macros: `open` takes their outputs as
free and their inputs as observed (bypass or RAM-sequential patterns, which the netlist does not have); `x` takes the outputs as unknown and
the inputs as not observed (what the netlist can do today).
Fault sites: every input and output pin of every logic cell, tie cell outputs, flop D and Q. Left out and counted: flop clock, set and scan
pins (exercised by the chain flush test, not simulated here) and the SRAM macro pins (MBIST).
Node lines: type a b, with 0 free, 1 unknown, 2 zero, 3 one, 4 and, 5 or, 6 not, 7 buffer. Fanins come first.
"""
import collections
import json
import re
import sys

nl, lib, out, meta = sys.argv[1:5]
ram = dict(a.split("=") for a in sys.argv[5:]).get("ram", "open")
HD = "sky130_fd_sc_hd__"
PHYSICAL = re.compile(r"(diode|decap|fill|tapvpwrvgnd|ef_decap)_\d+$")


def functions(path):
    """{cell: (input pins, {output pin: function})} from the liberty."""
    cells, text = {}, open(path).read()
    parts = re.split(r"\n\s*cell\s*\(\s*\"?(\w+)\"?\s*\)\s*\{", text)
    for name, body in zip(parts[1::2], parts[2::2]):
        pins = re.split(r"\n\s*pin\s*\(\s*\"?(\w+)\"?\s*\)\s*\{", body)
        ins, outs = [], {}
        for p, b in zip(pins[1::2], pins[2::2]):
            d = re.search(r"direction\s*:\s*\"?(\w+)", b)[1]
            f = re.search(r"\n\s*function\s*:\s*\"(.*?)\"", b)
            if d == "input" and p not in ins:  # scan flops list their pins again in test_cell
                ins.append(p)
            elif d == "output" and f:
                outs.setdefault(p, f[1])
        cells[name] = ins, outs
    return cells


nodes, site, observed = [], [], []


def node(t, a=0, b=0):
    nodes.append((t, a, b))
    return len(nodes)-1


def build(text, value):
    """Nodes for a liberty function; value maps pin names to nodes."""
    tok, i = re.findall(r"\w+|[()&|!^]", text), 0

    def term():
        nonlocal i
        t = tok[i]
        i += 1
        if t == "!":
            return node(6, term())
        if t == "(":
            x = expr()
            assert tok[i] == ")", text
            i += 1
            return x
        return {"0": lambda: node(2), "1": lambda: node(3)}.get(t, lambda: value[t])()

    def conj():
        nonlocal i
        x = term()
        while i < len(tok) and tok[i] in "&(!" or i < len(tok) and re.match(r"\w", tok[i]):
            i += tok[i] == "&"
            x = node(4, x, term())
        return x

    def expr():
        nonlocal i
        x = conj()
        while i < len(tok) and tok[i] in "|^":
            op, i = tok[i], i+1
            y = conj()
            x = node(5, x, y) if op == "|" else node(5, node(4, x, node(6, y)), node(4, node(6, x), y))
        return x
    x = expr()
    assert i == len(tok), text
    return x


def main():
    fn, text = functions(lib), open(nl).read()
    ports = {}
    for d, r, n in re.findall(r"^\s*(input|output)\s+(?:wire\s+)?(\[\d+:\d+\])?\s*(\S+?)\s*;", text, re.M):
        a, b = map(int, r[1:-1].split(":")) if r else (0, 0)
        for k in range(min(a, b), max(a, b)+1):
            ports[f"{n}[{k}]" if r else n.lstrip("\\")] = d
    logic, driver, kind, left_out, flops, macros = {}, {}, collections.Counter(), collections.Counter(), {}, {}
    for master, inst, body in re.findall(r"^\s*(sky130_\w+)\s+(\S+)\s*\((.*?)\);", text, re.M | re.S):
        pins = {}
        for k, v in re.findall(r"\.(\w+)\(\s*([^()]*?)\s*\)", body):
            nets = [x.strip().lstrip("\\") for x in v.strip("{} \n").split(",")]
            for i, x in enumerate(reversed(nets)):
                pins[f"{k}[{i}]" if len(nets) > 1 else k] = x
        inst = inst.lstrip("\\")
        if "sram" in master:
            macros[inst] = pins
            left_out["SRAM macro pins"] += 2*len(pins)
            continue
        if PHYSICAL.search(master):
            continue
        ins, outs = fn[master]
        kind[re.sub(r"_\d+$", "", master.removeprefix(HD))] += 1
        if "CLK" in ins:
            flops[inst] = pins
            left_out["flop clock, set and scan pins"] += 2*sum(p in pins for p in ins if p != "D")
        else:
            logic[inst] = pins, ins, outs
            for p in outs:
                if pins.get(p):
                    driver[pins[p]] = inst
    alias = {a.lstrip("\\"): b.lstrip("\\") for a, b in re.findall(r"^\s*assign\s+(\S+)\s*=\s*(\S+)\s*;", text, re.M)}
    net, name = {"1'b0": node(2), "1'b1": node(3)}, {}
    free_nets, seen_nets = [], []  # in the order of the free nodes and of the observed list, for check_verilog.py
    for p, d in ports.items():
        if d == "input":
            net[p] = node(0)
            free_nets.append(p)
    free = len(ports)
    for inst, pins in flops.items():
        for q in ("Q", "Q_N"):
            if pins.get(q):
                assert q == "Q", inst
                net[pins[q]] = node(0)
                free_nets.append(pins[q])
                site.append(net[pins[q]])
                name[net[pins[q]]] = f"{inst}/{q}"
    for inst, pins in macros.items():
        for p, x in pins.items():
            if p.startswith("dout") and x:
                net[x] = node(0 if ram == "open" else 1)
                free_nets += [x] if ram == "open" else []
    sys.setrecursionlimit(1000000)

    def value(n):
        """The node of a net; builds its cell first. Iterative, the logic is deep."""
        stack = [n]
        while stack:
            x = stack[-1]
            if x in net:
                stack.pop()
                continue
            if x in alias:
                if alias[x] in net:
                    net[x] = net[alias[x]]
                else:
                    stack.append(alias[x])
                continue
            assert x in driver, ("no driver", x)
            pins, ins, outs = logic[driver[x]]
            need = [pins[p] for p in ins if pins[p] not in net]
            if need:
                assert len(stack) < 500000, "loop"
                stack += need
                continue
            v = {}
            for p in ins:
                v[p] = node(7, net[pins[p]])
                site.append(v[p])
                name[v[p]] = f"{driver[x]}/{p}"
            for p, f in outs.items():
                if not pins.get(p):
                    continue
                y = build(f, v)
                if y in v.values():
                    y = node(7, y)
                net[pins[p]] = y
                site.append(y)
                name[y] = f"{driver[x]}/{p}"
        return net[n]
    for x in list(driver):
        value(x)
    for inst, pins in flops.items():
        d = node(7, value(pins["D"]))
        site.append(d)
        name[d] = f"{inst}/D"
        observed.append(d)
        seen_nets.append(pins["D"])
    for p, d in ports.items():
        if d == "output" and (p in driver or p in alias or p in net):
            observed.append(value(p))
            seen_nets.append(p)
    if ram == "open":
        for inst, pins in macros.items():
            for p, x in pins.items():
                if x and not p.startswith("dout") and p not in ("clk0", "clk1"):
                    observed.append(node(7, value(x)))
                    seen_nets.append(x)
    assert len(set(site)) == len(site)
    with open(out, "w") as f:
        f.write(f"{len(nodes)} {len(site)} {len(observed)}\n")
        f.writelines("%d %d %d\n" % n for n in nodes)
        f.write(" ".join(map(str, site))+"\n"+" ".join(map(str, observed))+"\n")
    info = dict(netlist=nl, ram=ram, cells=sum(kind.values()), logic_cells=len(logic), flops=len(flops), macros=len(macros), ports=free, nodes=len(nodes),
                free_inputs=sum(n[0] == 0 for n in nodes), unknown_inputs=sum(n[0] == 1 for n in nodes), observed=len(observed),
                sites=len(site), faults=2*len(site), left_out_faults=left_out)
    json.dump(dict(info, names=[name[s] for s in site], free_nets=free_nets, observed_nets=seen_nets), open(meta, "w"))
    print(json.dumps(info))


if __name__ == "__main__":
    main()
