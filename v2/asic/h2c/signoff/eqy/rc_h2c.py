"""H2C register-correspondence CEC. The proof core is H2's rc_cec.py, unchanged; only the inputs differ.

python3 rc_h2c.py pair|rtl|rtl_bad <gate netlist under /work>
python3 rc_h2c.py route|route_bad <routed netlist under /work>   gold is the s4 synthesis netlist that the rtl case proved
/work is ~/fv2_asic (ro), /v2 is the checkout's v2 (ro), cwd is a fresh job directory.
pair stops after flop matching and lists what is left (used to derive private.json).
"""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time

import rc_cec as rc

TOP = "fault_v_h2c_top"
FLOPS = 11334
WORKERS = 4
CONFIG = "71b352b4632655ebe39c225bb89932b760dbcffd08cb2a2266e3214d73e34d83"
S4 = "c4f67eaa304e79d643c503b4b4871e8e4c42a8b4296c46e9b096eed2efd87fae"  # mapped_top_h2c_s4.v, proved in p1_eqy_rtl_20261222T065322Z_b23ff1d
LIB = "8e78e14442062dba34d414fca6490b2f6b96038d4510d1438ca44fee31487135"
# cells without a logic function: stripped from a routed netlist, none exist in the synthesis netlist
PHYSICAL = re.compile(r"^[ \t]*sky130_fd_sc_hd__(?:decap_(?:3|4|6|8|12)|fill_[1248]|tapvpwrvgnd_1|diode_2)\s+[^;]+;", re.M)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def control(a, b, private):
    """The inverted D must FAIL with a replayed witness; one renamed flop must stay unmatched."""
    pairs = rc.pair(a, b)
    rc.require(len(pairs) == FLOPS == len(a.ff) == len(b.ff), "control needs every pair")
    g = rc.AIG()
    left, right = {}, {}
    for name, bit in a.inputs.items():
        left[bit] = right[b.inputs[name]] = g.input("PI " + name)
    for q, (r, name) in pairs.items():
        left[q] = right[r] = g.input("Q " + name)
    (q, r, name), = [(q, r, n) for q, (r, n) in pairs.items() if b.instances[r] == private["target"]]
    rc.require(name == private["target_name"], name)
    root = g.xor(g.evaluate(a, left)(a.ff[q][1]["D"]), g.evaluate(b, right)(b.ff[r][1]["D"]))
    result, method = rc.prove(g, root, "cex00000")
    Path("mapping.tsv").rename("before_rename.tsv")
    r2, = [r for r in b.ff if b.instances[r] == private["rename"]]
    q2, = [q for q in pairs if pairs[q][0] == r2]
    b.instances[r2] = "renamed_control"
    after = rc.pair(a, b)
    ok = result == "FAIL" and after == {k: v for k, v in pairs.items() if k != q2}
    rc.dump("counts.json", dict(control=name, result=result, method=method, matched=len(after),
                               status="CONTROL_DETECTED" if ok else "CONTROL_MISSED"))
    print(result, method, len(after), "CONTROL_DETECTED" if ok else "CONTROL_MISSED")
    return ok


def worker(w, graph, roots):
    """Every WORKERS-th cone in a private directory (rc.prove uses fixed file names)."""
    d = Path(f"w{w}")
    d.mkdir()
    os.chdir(d)
    totals = Counter()
    with open("results.tsv", "w", buffering=1) as table:
        for i, name, x, y in roots:
            start = time.monotonic()
            root = graph.xor(x, y)
            tag = f"cex{i:05d}"
            result, method = rc.prove(graph, root, tag)
            totals[result] += 1
            print(i, name, result, method, *(len(graph.cone(n)) for n in (x, y, root)), round(time.monotonic()-start, 3),
                  f"w{w}/{tag}.json" if result == "FAIL" else "-", file=table, sep="\t")
    rc.dump("totals.json", totals)
    os._exit(0)


def pair_instances(a, b, renamed):
    """Routed against synthesised netlist: the same flop instance on both sides, or its recorded new name after a resize.

    A pairing is only a hypothesis: every next-state function and output is proved with it. Clock and reset must match exactly.
    """
    left = {name: q for q, name in a.instances.items()}
    pairs, seen = {}, set()
    with open("mapping.tsv", "w") as f:
        print("gold", "gate", "reset_value", sep="\t", file=f)
        for r, name in b.instances.items():
            q = left.get(renamed.get(name, name))
            if q is None or q in pairs or a.control(q) != b.control(r) or not a.control(q)[0] or not a.control(q)[2]:
                continue
            pairs[q] = (r, a.instances[q])
            seen.add(r)
            print(a.instances[q], name, "1" if a.control(q)[1] else "-", sep="\t", file=f)
    Path("unmatched_gold.txt").write_text("".join(a.instances[q] + "\n" for q in a.ff if q not in pairs))
    Path("unmatched_gate.txt").write_text("".join(b.instances[r] + "\n" for r in b.ff if r not in seen))
    return pairs


def compare(a, b, pairs=None):
    """rc.compare for the full proof, with the cones shared between forked workers. Same pairs, graph and prove()."""
    pairs = rc.pair(a, b) if pairs is None else pairs
    counts = dict(matched=len(pairs), unmatched_gold=len(a.ff)-len(pairs), unmatched_gate=len(b.ff)-len(pairs), status="OPEN")
    rc.dump("counts.json", counts)
    rc.require(a.signature == b.signature, "different interfaces")
    if not len(pairs) == len(a.ff) == len(b.ff) == FLOPS:
        return False
    g = rc.AIG()
    left, right = {}, {}
    for name, bit in a.inputs.items():
        left[bit] = right[b.inputs[name]] = g.input("PI " + name)
    for q, (r, name) in pairs.items():
        left[q] = right[r] = g.input("Q " + name)
    gold, gate = g.evaluate(a, left), g.evaluate(b, right)
    jobs = [("D " + name, gold(a.ff[q][1]["D"]), gate(b.ff[r][1]["D"])) for q, (r, name) in pairs.items()]
    jobs += [("OUT " + name, gold(bit), gate(b.outputs[name])) for name, bit in a.outputs.items()]
    jobs = [(i, *j) for i, j in enumerate(jobs)]
    counts["groups"] = len(jobs)
    rc.dump("counts.json", counts)
    a.logic.clear(), b.logic.clear()
    pids = []
    for w in range(WORKERS):
        pid = os.fork()
        if not pid:
            worker(w, g, jobs[w::WORKERS])
        pids.append(pid)
    clean = all(os.waitpid(pid, 0)[1] == 0 for pid in pids)
    rows = sorted((line for w in range(WORKERS) for line in Path(f"w{w}/results.tsv").read_text().splitlines()),
                  key=lambda line: int(line.split("\t")[0]))
    Path("results.tsv").write_text("id\toutput\tresult\tmethod\tgold_nodes\tgate_nodes\tmiter_nodes\tseconds\tcex\n" + "\n".join(rows) + "\n")
    totals = Counter(PROVED=0, FAIL=0, TIMEOUT=0)
    totals.update(line.split("\t")[2] for line in rows)
    ids = [int(line.split("\t")[0]) for line in rows]
    counts.update(totals)
    passed = clean and ids == list(range(len(jobs))) and totals["PROVED"] == len(jobs)
    counts["status"] = "PROVED" if passed else "OPEN"
    rc.dump("counts.json", counts)
    print(counts)
    return passed


def main(case, netlist):
    rc.require(case in ("pair", "rtl", "rtl_bad", "route", "route_bad"), case)
    design = Path("/work/design_h2c")
    config = design / "runs/h2c_s4/06-yosys-synthesis/config.json"
    manifest = design / "source_identity_h2c_s4.sha256"
    cfg = json.loads(config.read_text())
    lib = Path(cfg["PDK_ROOT"]) / "sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
    bb = design / "macros/blackbox.v"
    net = (Path("/work") / netlist).resolve()
    files = list(map(Path, cfg["VERILOG_FILES"]))
    slang = next(Path("/nix/store").glob("*-yosys-slang/share/yosys/plugins/slang.so"))
    hashes = {str(p): sha(p) for p in [config, manifest, lib, net, slang, *files]}
    rc.require(hashes[str(config)] == CONFIG and hashes[str(lib)] == LIB, "s4 pin mismatch")
    identity = {design / path: h for h, path in map(str.split, manifest.read_text().splitlines())}
    rc.require(len(set(files)) == len(files) == 37 and bb in files, "file list")
    sources = []
    for p in files:
        rc.require(identity[p] == hashes[str(p)], "staged source changed: " + str(p))
        if p != bb:  # the checkout must hold the same text; read the checkout
            local = Path("/v2") / p.relative_to(design)
            hashes[str(local)] = sha(local)
            rc.require(local.read_bytes().replace(b"\r\n", b"\n") == p.read_bytes().replace(b"\r\n", b"\n"), str(local))
            p = local
        sources.append(p)
    rc.dump("inputs.json", hashes)
    private = json.loads(Path("private.json").read_text())
    rc.PRIVATE.clear()
    rc.PRIVATE.update(private["map"])
    expose = "select -assert-count 18 t:sky130_sram*\nexpose -evert t:sky130_sram*\n"
    route = case.startswith("route")
    synth = design / "mapped_top_h2c_s4.v"
    if route:  # the netlist the rtl case proved equal to the RTL
        hashes[str(synth)] = sha(synth)
        rc.require(hashes[str(synth)] == S4, "not the proved s4 netlist")
        rc.dump("inputs.json", hashes)
    gold = rc.prepare("gold", f"""read_liberty -ignore_miss_func -ignore_miss_dir {lib}
read_verilog {bb} {synth}
hierarchy -check -top {TOP}
{expose}flatten
""", TOP) if route else rc.prepare("gold", f"""plugin -i {slang}
read_slang --top {TOP} -DPDK_sky130A -DSCL_sky130_fd_sc_hd -D__librelane__ -D__pnr__ {' '.join(map(str, sources))}
synth -flatten -noabc -top {TOP}
{expose}splitnets
setundef -zero
""", TOP)
    original = net.read_text()
    raw, stripped = PHYSICAL.subn("", original)
    print("stripped physical cells", stripped)
    if case.endswith("_bad"):  # invert the D pin of one flop and nothing else
        raw, n = re.subn(rf"(sky130_fd_sc_hd__df\w+ {private['target']} \([^;]*?\.D\()(.*?)\)",
                         r"\1ctl_n)", raw, flags=re.S)
        old = re.search(rf"sky130_fd_sc_hd__df\w+ {private['target']} \([^;]*?\.D\((.*?)\)", original, re.S)[1]
        rc.require(n == 1 and raw.count("endmodule") == 1 and "ctl_n" not in original, "control edit")
        print("control: inverted the D pin of", private["target"], "net", old)
        raw = raw.replace("endmodule", f" wire ctl_n;\n sky130_fd_sc_hd__inv_1 ctl_inv (.A({old}), .Y(ctl_n));\nendmodule")
    Path("gate.v").write_text(raw)
    gate = rc.prepare("gate", f"""read_liberty -ignore_miss_func -ignore_miss_dir {lib}
read_verilog {bb} gate.v
hierarchy -check -top {TOP}
{expose}flatten
""", TOP)
    if case == "pair":
        pairs = rc.pair(gold, gate)
        print("gold", len(gold.ff), "gate", len(gate.ff), "pairs", len(pairs), "same ports", gold.signature == gate.signature)
        return True
    if route:
        renamed = json.loads(Path("renamed.json").read_text()) if Path("renamed.json").exists() else {}
        pairs = pair_instances(gold, gate, renamed)
        print("gold", len(gold.ff), "gate", len(gate.ff), "pairs", len(pairs), "renamed", len(renamed))
        ok = compare(gold, gate, pairs)
        if case == "route":
            return ok
        # control: exactly the inverted flop fails, everything else is still proved
        bad = [line.split("\t")[1] for line in Path("results.tsv").read_text().splitlines()[1:] if line.split("\t")[2] != "PROVED"]
        counts = json.loads(Path("counts.json").read_text())
        hit = bad == ["D " + private["target"]] and counts["FAIL"] == 1
        rc.dump("counts.json", {**counts, "status": "CONTROL_DETECTED" if hit else "CONTROL_MISSED", "failing": bad})
        print("failing", bad, "CONTROL_DETECTED" if hit else "CONTROL_MISSED")
        return hit
    return control(gold, gate, private) if case == "rtl_bad" else compare(gold, gate)


if __name__ == "__main__":
    rc.dump("counts.json", {"status": "SETUP"})
    sys.exit(0 if main(*sys.argv[1:]) else 1)
