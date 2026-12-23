"""Checks of the H2L hardware against the model: python3 check.py <repo v2> <work> <step>; every step writes <work>/check_<step>.json
good     the signature repeats from other initial flop and SRAM values and after other waiting times; the hardware compares it with the golden one.
         Then the compressed patterns on the same netlist; a changed response bit is found
faults   600 injected faults: signature of the gate netlist = signature that lbist.cpp predicts
badtap   control: one tap of the phase shifter moved, the signature must differ
pdk      the same self test (8 patterns) with the Verilog models of the PDK in Icarus, unknown values included
equal    with test_mode = 0 every next state, output and SRAM pin is that of the original netlist, whatever the added flops hold (ABC)
"""
from concurrent.futures import ThreadPoolExecutor
import json
import pathlib
import random
import re
import shutil
import subprocess
import sys

V2, W, step = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
H = V2 / "p9/lbist"
LIB, NL = W / "map_base/lib.lib", W / "h2l_scan.nl.v"
CFG = "g22"
R = pathlib.Path.home() / "fv2_asic"


def sh(*a, **k):
    p = subprocess.run([str(x) for x in a], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **k)
    assert p.returncode == 0, (a[:4], p.stdout[-1500:])
    return p.stdout


def build(d, faults="-", cfg=None):
    d = W / d
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir()
    out = sh("python3", "-B", H / "gates.py", NL, LIB, W / "h2l.json", faults, d / "core.v")
    (d / "h2l_cfg.svh").write_text(cfg or (W / f"{CFG}.svh").read_text())
    shutil.copy(W / f"{CFG}_def.svh", d / "def.svh")
    for f in ("h2l_test.sv", "h2l_top.sv", "sim.cpp"):
        shutil.copy(H / f, d / f)
    more = ["+define+H2L_FAULT"] if faults != "-" else []
    flags = "-O1 -march=native -DH2L_COUT=2" + (" -DH2L_FAULT" if more else "")
    sh("verilator", "--cc", "--exe", "--build", "-j", "5", "-O3", "--x-assign", "unique", "--x-initial", "unique", "-Wno-fatal", "-Wno-lint", "--top-module", "h2l_top",
       "-CFLAGS", flags, *more, "def.svh", "h2l_test.sv", "h2l_top.sv", "core.v", "sim.cpp", "-o", "sim", cwd=d)
    return d / "obj_dir/sim", out


def run(sim, *a, seed=1):
    t = sh(sim, "+verilator+rand+reset+2", f"+verilator+seed+{seed}", *a)
    m = re.search(r"SELF patterns (\d+) signature (\w+) pass (\d) done (\d) cycles (\d+)", t)
    if m:
        return dict(patterns=int(m[1]), signature=m[2], ok=int(m[3]), done=int(m[4]), cycles=int(m[5]))
    m = re.search(r"SCAN patterns (\d+) compared bits (\d+) wrong cycles (\d+) first wrong pattern (\d+) cycles (\d+)", t)
    return dict(zip(("patterns", "compared_bits", "wrong_cycles", "first_wrong", "cycles"), map(int, m.groups())))


def model(patterns, *a):
    return sh(W / "lbist", "sign" if a else "selftest", W / "h2l", W / f"{CFG}.cfg", W / f"tmp_{step}", f"patterns={patterns}", "threads=5", *a)


def good():
    long = 16384
    t = model(long)
    sig = dict(re.findall(r"SIGNATURE (\d+) (\w+)", t))
    sim, info = build("vl_good")
    jobs = [(256, sig["256"], 0, idle, seed) for seed, idle in ((11, 0), (12, 1), (13, 7), (14, 100), (15, 1000))] + [(256, sig["256"][:-1] + "%x" % (int(sig["256"][-1], 16) ^ 1), 0, 0, 16), (long, sig[str(long)], 0, 3, 17)]
    with ThreadPoolExecutor(7) as ex:
        r = list(ex.map(lambda j: run(sim, "self", *j[:4], seed=j[4]), jobs))
    ok = all(x["signature"] == sig["256"] and x["done"] for x in r[:6]) and [x["ok"] for x in r] == [1, 1, 1, 1, 1, 0, 1] and r[6]["signature"] == sig[str(long)]
    s = scan(sim)
    return dict(model=sig, runs=r, compressed=s, gates=info.strip(), **{"pass": ok and s["pass"]})


def faults():
    info, rng, patterns = json.load(open(W / "h2l.json")), random.Random(5), 256
    n = len(info["names"])
    pick = {(rng.randrange(n), rng.randrange(2)) for _ in range(500)}
    sh(W / "lbist", "selftest", W / "h2l", W / f"{CFG}.cfg", W / "short", f"patterns={patterns}", "threads=5")
    missed = [(s, v) for s, l in enumerate(open(W / "short.faults")) for v in (0, 1) if l[v] != "d"]
    pick = sorted(pick | set(rng.sample(missed, 100)))
    (W / "sample.txt").write_text("".join(f"{s} {v}\n" for s, v in pick))
    t = model(patterns, f"faults={W / 'sample.txt'}")
    want = {(int(a), int(b)): (sig, kind) for a, b, sig, kind in re.findall(r"FAULT (\d+) (\d) (\w+) (\w+)", t)}
    golden = re.search(r"GOOD \d+ (\w+)", t)[1]
    sim, made = build("vl_fault", W / "sample.txt")
    with ThreadPoolExecutor(8) as ex:
        got = dict(zip(pick, ex.map(lambda p: run(sim, "self", patterns, golden, 2 * p[0] + p[1] + 1, 0, seed=100 + p[0]), pick)))
        again = {p: run(sim, "self", patterns, golden, 2 * p[0] + p[1] + 1, 0, seed=7) for p in pick if want[p][1] == "vague"}
        base = run(sim, "self", patterns, golden, 0, 0)
    c = dict(sample=len(pick), exact=0, detected=0, silent=0, chain_faults=0, unknown_faults=0, unknown_not_repeatable=0, wrong=[])
    for p in pick:
        sig, kind = want[p]
        g = got[p]["signature"]
        if kind == "vague":  # the fault lets an SRAM output through: no prediction, and often no repeatable signature
            c["unknown_faults"] += 1
            c["unknown_not_repeatable"] += g != again[p]["signature"]
        elif info["names"][p[0]].endswith("/Q") and info["names"][p[0]].rsplit("/", 1)[0] in info["place"]:  # breaks the chain as well
            c["chain_faults"] += 1
            if g == golden:
                c["wrong"].append([p, info["names"][p[0]], sig, g])
        else:
            c["exact"] += 1
            c["detected" if sig != golden else "silent"] += 1
            if g != sig or got[p]["ok"] != (sig == golden):
                c["wrong"].append([p, info["names"][p[0]], sig, g])
    c.update(patterns=patterns, golden=golden, good_with_fault_logic=base["signature"], gates=made.strip())
    c["pass"] = not c["wrong"] and base["signature"] == golden and c["exact"] > 400 and c["silent"] > 50 and c["detected"] > 300
    return c


def scan(sim):
    lines = (W / "c22.vec").read_text().split("\n")
    a, b = lines[700].split(" ")
    lines[700] = a + " " + b[:60] + "%x" % (int(b[60], 16) ^ 1) + b[61:]
    (W / "bad.vec").write_text("\n".join(lines))
    with ThreadPoolExecutor(3) as ex:
        r = list(ex.map(lambda j: run(sim, "scan", j[0], seed=j[1]), ((W / "c22.vec", 3), (W / "c22.vec", 4), (W / "bad.vec", 3))))
    return dict(runs=r[:2], control=r[2], **{"pass": not r[0]["wrong_cycles"] and not r[1]["wrong_cycles"] and r[2]["wrong_cycles"] == 1 and r[2]["first_wrong"] == 700})


def badtap():
    cfg = (W / f"{CFG}.svh").read_text()
    m = re.search(r"s\[(\d+)\]", cfg)
    bad = cfg[:m.start(1)] + str((int(m[1]) + 1) % 64) + cfg[m.end(1):]
    sim, _ = build("vl_badtap", cfg=bad)
    sig = dict(re.findall(r"SIGNATURE (\d+) (\w+)", model(256)))["256"]
    r = run(sim, "self", 256, sig)
    return dict(run=r, model=sig, **{"pass": r["done"] == 1 and r["signature"] != sig and not r["ok"]})


def pdk():
    d = W / "pdk"
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir()
    P = next(R.glob("pdk/ciel/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd/verilog"))
    for f in (P / "primitives.v", P / "sky130_fd_sc_hd.v", R / "macros/sky130_sram_2kbyte_1rw1r_32x512_8_sim_model.v", NL, H / "h2l_test.sv", H / "h2l_top.sv"):
        shutil.copy(f, d / f.name)
    shutil.copy(W / f"{CFG}.svh", d / "h2l_cfg.svh")
    shutil.copy(W / f"{CFG}_def.svh", d / "def.svh")
    sig = dict(re.findall(r"SIGNATURE (\d+) (\w+)", model(8)))["8"]
    (d / "tb.sv").write_text(f"""`timescale 1ns/1ps
module tb; reg clk = 0, start = 0, sh = 0; reg [1:0] mode = 0, ci = 0; wire [1:0] co; wire busy, done, pass; reg [87:0] set = {{64'h{sig}, 24'd8}}; reg [63:0] s; integer i, n = 0;
h2l_top d(.clk(clk), .reset_n(1'b1), .uart_rx(1'b1), .gpio_in(2'b0), .uart_tx(), .running(), .boot_error(), .gpio_out(), .debug_status(), .fault_pc(), .fault_addr(),
  .mode(mode), .start(start), .ch_shift(sh), .ch_clear(1'b0), .ch_in(ci), .ch_out(co), .busy(busy), .done(done), .pass(pass));
always #20 clk = ~clk;
initial begin repeat (4) @(negedge clk); mode = 1; sh = 1; for (i = 0; i < 88; i = i+1) begin ci = {{1'b0, set[i]}}; @(negedge clk); end
sh = 0; start = 1; @(negedge clk); start = 0; while (done !== 1'b1 && n < 5000) begin @(negedge clk); n = n+1; end
i = pass; sh = 1; #1; $write("PDK done %b pass %b cycles %0d signature ", done, i[0], n); for (i = 0; i < 64; i = i+1) begin s[i] = co[0]; @(negedge clk); #1; end $display("%h", s); $finish; end
endmodule
""")
    sh("iverilog", "-g2012", "-DFUNCTIONAL", "-DUNIT_DELAY=", "-o", "t.vvp", "-s", "tb", "def.svh", "primitives.v", "sky130_fd_sc_hd.v", "sky130_sram_2kbyte_1rw1r_32x512_8_sim_model.v", NL.name, "h2l_test.sv", "h2l_top.sv", "tb.sv", cwd=d)
    t = sh("vvp", "-n", "t.vvp", cwd=d)
    m = re.search(r"PDK done (\w) pass (\w) cycles (\d+) signature (\w+)", t)
    return dict(done=m[1], ok=m[2], cycles=int(m[3]), signature=m[4], model=sig, **{"pass": m[1] == "1" and m[2] == "1" and m[4] == sig})


def equal():
    d = W / "equal"
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir()
    s1 = R / "design_h2/runs/s1/06-yosys-synthesis/fault_v_asic_top.nl.v"
    strip = lambda x: x.strip().lstrip("\\")

    def network(name, nl):
        """Node lists with keys instead of net names: ports, flop/D, flop/Q, macro/pin[bit]."""
        sh("python3", "-B", V2 / "asic/h2d/atpg/net.py", nl, LIB, d / f"{name}.net", d / f"{name}.json", "ram=open")
        info, l = json.load(open(d / f"{name}.json")), open(d / f"{name}.net").read().split("\n")
        n, s, o = map(int, l[0].split())
        nodes = [tuple(map(int, x.split())) for x in l[1:1 + n]]
        names = dict(zip(map(int, l[1 + n].split()), info["names"]))
        obs = list(map(int, l[2 + n].split()))
        text = open(nl).read()
        macros = []
        for inst, body in re.findall(r"^\s*sky130_sram\w+\s+(\S+)\s*\((.*?)\);", text, re.M | re.S):
            for k, v in re.findall(r"\.(\w+)\(\s*([^()]*?)\s*\)", body):
                nets = [strip(x) for x in v.strip("{} \n").split(",")]
                for i, x in enumerate(reversed(nets)):
                    macros.append((re.sub(r"\.macro$", "", strip(inst)), f"{k}[{i}]" if len(nets) > 1 else k, x))
        free = [i for i, x in enumerate(nodes) if x[0] == 0]
        dout = [(a, b) for a, b, x in macros if b.startswith("dout") and x]
        ports = len(free) - len(dout) - sum(names.get(i, "").endswith("/Q") for i in free)
        ins = {}
        for i, net in zip(free[:ports], info["free_nets"]):
            ins["port " + net] = i
        for i in free[ports:len(free) - len(dout)]:
            ins["flop " + names[i][:-2]] = i
        for i, k in zip(free[len(free) - len(dout):], dout):
            ins["sram " + "/".join(k)] = i
        outs, k = {}, 0
        pins = [(a, b) for a, b, x in macros if x and not b.startswith("dout") and b not in ("clk0", "clk1")]
        flops = sum(x.startswith("flop ") for x in ins)
        for j, i in enumerate(obs):
            if j < flops:
                outs["flop " + names[i][:-2]] = i
            elif j < len(obs) - len(pins):
                outs["port " + info["observed_nets"][j]] = i
            else:
                outs["sram " + "/".join(pins[j - len(obs) + len(pins)])] = i
        assert len(outs) == len(obs) and len(ins) == len(free)
        return nodes, ins, outs

    def blif(path, net, ins, outs, inputs, outputs, tie, swap=None):
        nodes, by = net, {i: k for k, i in ins.items()}
        t = [".model m", ".inputs " + " ".join(f"i{k}" for k in range(len(inputs))), ".outputs " + " ".join(f"o{k}" for k in range(len(outputs)))]
        num = {k: n for n, k in enumerate(inputs)}
        for i, (kind, a, b) in enumerate(nodes):
            if kind == 0:
                k = by[i]
                t += [f".names n{i}"] + (["1"] if tie.get(k) else []) if k in tie else [f".names i{num[k]} n{i}", "1 1"]
            elif kind in (2, 3):
                t += [f".names n{i}"] + (["1"] if kind == 3 else [])
            else:
                t += {4: [f".names n{a} n{b} n{i}", "11 1"], 5: [f".names n{a} n{b} n{i}", "1- 1", "-1 1"], 6: [f".names n{a} n{i}", "0 1"], 7: [f".names n{a} n{i}", "1 1"]}[kind]
        order = [outs[k] if k in outs else None for k in outputs]
        if swap:
            order[swap[0]], order[swap[1]] = order[swap[1]], order[swap[0]]
        for k, i in enumerate(order):
            t += [f".names n{i} o{k}", "1 1"] if i is not None else [f".names o{k}"]
        path.write_text("\n".join(t + [".end"]) + "\n")

    a, b = network("h2", s1), network("h2l", NL)
    added = sorted(k for k in b[1] if k not in a[1] and k.startswith("flop "))
    tie = {"port test_mode": 0, "port scan_enable_0": 0}
    new = set(b[1]) - set(a[1]) - set(tie) - set(added)  # chain inputs, and the read ports that H2 does not use
    assert set(a[1]) <= set(b[1]) and all(k.startswith("port scan_in_") or re.match(r"sram .*imem.*/dout1", k) for k in new), sorted(new)[:5]
    inputs = sorted((set(a[1]) | set(b[1])) - set(tie))  # free on both sides, the added flops too: they may hold any value
    more = sorted(k for k in b[2] if k not in a[2] and not k.startswith("port scan_out_"))
    assert more == added, (len(more), len(added))
    outputs = sorted(a[2]) + more
    blif(d / "a.blif", *a, inputs, outputs, {})
    blif(d / "b.blif", *b, inputs, outputs, tie)
    x = [k for k, o in enumerate(outputs) if o.startswith("flop ")][100:102]
    blif(d / "bad.blif", *b, inputs, outputs, tie, x)
    blif(d / "on.blif", *b, inputs, outputs, {**tie, "port test_mode": 1})
    dock = ["docker", "run", "--rm", "--network", "none", "--memory=8000m", "-v", f"{d}:/w", "-w", "/w", "sha256:62371fe7", "timeout", "900", "yosys-abc", "-c"]
    with ThreadPoolExecutor(3) as ex:
        t = dict(zip(("b", "bad", "on"), ex.map(lambda n: sh(*dock, f"read_blif a.blif; strash; print_stats; read_blif {n}.blif; strash; print_stats; cec -T 800 a.blif {n}.blif"), ("b", "bad", "on"))))
    sizes = re.findall(r"i/o = *(\d+)/ *(\d+)", t["b"])
    r = dict(outputs=len(outputs), added_flops=len(added), equivalent="Networks are equivalent" in t["b"], swapped_flops_found="NOT EQUIVALENT" in t["bad"],
             test_mode_on_differs="NOT EQUIVALENT" in t["on"], sizes=sizes)
    r["pass"] = r["equivalent"] and r["swapped_flops_found"] and r["test_mode_on_differs"] and sizes == [(str(len(inputs)), str(len(outputs)))] * 2
    return r


result = dict(good=good, faults=faults, badtap=badtap, pdk=pdk, equal=equal)[step]()
(W / f"check_{step}.json").write_text(json.dumps(result, indent=1) + "\n")
print(step, "PASS" if result["pass"] else "FAIL", json.dumps(result)[:1500])
