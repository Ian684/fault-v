"""Self test of atpg.cpp and net.py.

selftest.py <atpg binary> <work dir> [circuits]: random small circuits, every fault classified three ways: this file's own exhaustive
three-valued simulation, atpg brute=1, and atpg by SAT alone (random=0) and after random patterns. All must agree, and the stored
patterns must detect every fault marked detected in this file's simulation too.
selftest.py cells <liberty> <verilog of the cells> <iverilog output or -> <netlist>...: with `-` prints a test bench that lists the outputs of
every logic cell used in the netlists for all inputs; with the simulator's output compares it with the functions net.py builds.
"""
import pathlib
import random
import re
import struct
import subprocess
import sys


def circuit(rng):
    n_in, n_x = rng.randint(3, 8), rng.choice([0, 0, 1, 2])
    nodes = [(0, 0, 0)]*n_in+[(1, 0, 0)]*n_x+[(2, 0, 0)]*rng.randint(0, 1)+[(3, 0, 0)]*rng.randint(0, 1)
    for _ in range(rng.randint(5, 60)):
        t = rng.choice([4, 4, 5, 5, 6, 7])
        a, b = (rng.randrange(max(0, len(nodes)-rng.choice([6, 1000])), len(nodes)) for _ in "ab")
        nodes.append((t, a, b))
    sites = [i for i, n in enumerate(nodes) if n[0] not in (1, 2, 3) and rng.random() < .9] or [0]
    obs = sorted({rng.randrange(n_in, len(nodes)) for _ in range(rng.randint(1, 5))} | {len(nodes)-1})
    return nodes, sites, obs


def simulate(nodes, inputs, fault=None):
    """Node values 0, 1 or None (unknown)."""
    v, k = [], 0
    for i, (t, a, b) in enumerate(nodes):
        if t == 0:
            x, k = inputs[k], k+1
        elif t in (1, 2, 3):
            x = (None, 0, 1)[t-1]
        elif t == 4:
            x = 0 if 0 in (v[a], v[b]) else None if None in (v[a], v[b]) else 1
        elif t == 5:
            x = 1 if 1 in (v[a], v[b]) else None if None in (v[a], v[b]) else 0
        else:
            x = None if v[a] is None else 1-v[a] if t == 6 else v[a]
        v.append(fault[1] if fault and fault[0] == i else x)
    return v


def detected(nodes, sites, obs, patterns):
    good, out = [simulate(nodes, p) for p in patterns], set()
    for s in sites:
        for value in (0, 1):
            for p, g in zip(patterns, good):
                if g[s] == 1-value:
                    f = simulate(nodes, p, (s, value))
                    if any(g[o] is not None and f[o] is not None and g[o] != f[o] for o in obs):
                        out.add((s, value))
                        break
    return out


def circuits(binary, work, count):
    rng, faults, bad, untestable = random.Random(7), 0, 0, 0
    work = pathlib.Path(work)
    for c in range(count):
        nodes, sites, obs = circuit(rng)
        net = work/"t.net"
        net.write_text(f"{len(nodes)} {len(sites)} {len(obs)}\n"+"".join("%d %d %d\n" % n for n in nodes)+" ".join(map(str, sites))+"\n"+" ".join(map(str, obs))+"\n")
        n = sum(t[0] == 0 for t in nodes)
        want = detected(nodes, sites, obs, [[k >> i & 1 for i in range(n)] for k in range(1 << n)])
        faults += 2*len(sites)
        untestable += 2*len(sites)-len(want)
        for mode in (["brute=1"], ["random=0"], ["random=1", "budget=1"]):
            r = subprocess.run([binary, net, work/"t", "threads=2", f"seed={c+1}", *mode], capture_output=True, text=True)
            assert r.returncode == 0, (c, mode, r.returncode, r.stdout, r.stderr)
            got = {(s, v) for s, line in zip(sites, (work/"t.faults").read_text().split()) for v in (0, 1) if line[v] == "d"}
            if mode[0] != "random=1":
                assert "a" not in (work/"t.faults").read_text()
                bad += got != want
            else:
                bad += not got <= want
            if mode[0] != "brute=1":
                raw = (work/"t.patterns").read_bytes()
                ni, np = struct.unpack("<2Q", raw[:16])
                w = struct.unpack(f"<{(len(raw)-16)//8}Q", raw[16:])
                assert ni == n
                pats = [[w[p//64*n+i] >> p % 64 & 1 for i in range(n)] for p in range(np)]
                bad += not got <= detected(nodes, sites, obs, pats)
    print(f"SELFTEST {'PASS' if not bad else 'FAIL'} circuits {count} faults {faults} untestable {untestable} disagreements {bad}")
    return bad != 0


def cells(lib, verilog, out, netlists):
    sys.argv = ["net.py", "", "", "", ""]
    sys.path.insert(0, str(pathlib.Path(__file__).parent))
    import net
    fn = net.functions(lib)
    used = sorted({m for n in netlists for m in re.findall(r"^\s*(sky130_fd_sc_hd__\w+)\s+\S+\s*\(", open(n).read(), re.M)})
    used = [m for m in used if m in fn and fn[m][1] and "CLK" not in fn[m][0]]
    if out == "-":
        print(f'`timescale 1ns/1ps\n`define FUNCTIONAL\n`include "{verilog}"\nmodule t; reg [9:0] x; integer k;')
        for i, m in enumerate(used):
            ins, outs = fn[m]
            print(f"wire [{len(outs)-1}:0] y{i}; {m} u{i} ("+", ".join([f".{p}(x[{k}])" for k, p in enumerate(ins)]+[f".{p}(y{i}[{k}])" for k, p in enumerate(outs)])+");")
        print("initial begin for (k = 0; k < 1024; k = k+1) begin x = k; #1;")
        for i, m in enumerate(used):
            print(f'if (k < {1 << len(fn[m][0])}) $display("{m} %0d %b", k, y{i});')
        print("end end endmodule")
        return 0
    rows, bad = [line.split() for line in open(out) if line.startswith("sky130")], 0
    for m, k, y in rows:
        ins, outs = fn[m]
        net.nodes.clear()
        pins = {p: net.node(0) for p in ins}
        ys = [net.build(f, pins) for f in outs.values()]
        v = simulate(net.nodes, [int(k) >> i & 1 for i in range(len(ins))])
        bad += [str(v[a]) for a in ys] != list(reversed(y))
    assert {r[0] for r in rows} == set(used) and len(rows) == sum(1 << len(fn[m][0]) for m in used)
    print(f"CELLS {'PASS' if not bad else 'FAIL'} cells {len(used)} input combinations {len(rows)} differences {bad}")
    return bad != 0


if __name__ == "__main__":
    a = sys.argv[1:]
    raise SystemExit(cells(a[1], a[2], a[3], a[4:]) if a[0] == "cells" else circuits(a[0], a[1], int(a[2]) if len(a) > 2 else 400))
