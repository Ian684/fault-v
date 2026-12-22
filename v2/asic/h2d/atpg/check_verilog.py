"""Check net.py and the fault simulator of atpg.cpp against the scan netlist itself, simulated by Icarus with the PDK cell models.

check_verilog.py make <net.py's json> <prefix of atpg> <out dir> [parts]: test benches with the sampled faults of <prefix>.sample built into the
netlist (flops and SRAM macros removed: their outputs are inputs, their input nets are outputs) and the first 64 stored patterns.
check_verilog.py compare <net.py's json> <prefix of atpg> <simulator output>...: every fault must differ in exactly the patterns the C++
simulator says. With unknown SRAM outputs the cell models may know more than net.py's gates (a multiplexer with equal inputs and an unknown
select), so there Icarus may find more, never less.
"""
import json
import pathlib
import re
import struct
import sys


def esc(n):
    return n if n.startswith("1'b") or re.fullmatch(r"[A-Za-z_][\w$]*", n) else f"\\{n} "


def make(meta, prefix, out, parts=4):
    info, out = json.load(open(meta)), pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    text = open(info["netlist"]).read()
    sample = [tuple(map(int, line.split())) for line in open(f"{prefix}.sample")]
    sites = sorted({s for s, _, _ in sample})
    raw = open(f"{prefix}.patterns", "rb").read()
    n = struct.unpack("<2Q", raw[:16])[0]
    assert n == len(info["free_nets"])
    words = struct.unpack(f"<{n}Q", raw[16:16+8*n])
    (out/"patterns.hex").write_text("".join(f"{int(''.join(str(w >> p & 1) for w in reversed(words)), 2):x}\n" for p in range(64)))
    pin = {}
    for s in sites:
        inst, p = info["names"][s].rsplit("/", 1)
        pin.setdefault(inst, {})[p] = s
    cells, extra, buses = [], [], {}

    def net(x):
        """Name in the flat copy: bus bits become scalars of their own."""
        return esc(x.lstrip("\\"))
    for master, inst, body in re.findall(r"^\s*(sky130_\w+)\s+(\S+)\s*\((.*?)\);", text, re.M | re.S):
        name = inst.lstrip("\\")
        if "sram" in master or re.search(r"(diode|decap|fill|tapvpwrvgnd|ef_decap)_\d+$", master):
            continue
        pins = dict(re.findall(r"\.(\w+)\(\s*([^()]*?)\s*\)", body))
        todo = pin.get(name, {})
        if "sdf" in master or "__df" in master:
            for p, s in todo.items():
                extra.append((pins[p].lstrip("\\"), s, p))
            continue
        conn = []
        for p, x in pins.items():
            if p in ("VGND", "VNB", "VPB", "VPWR"):
                continue
            x = net(x) if x else ""
            if p in todo:
                s = todo[p]
                if p in ("X", "Y", "HI", "LO", "COUT", "SUM"):
                    conn.append(f".{p}(y{s})")
                    cells.append(f"wire y{s}; assign {x} = f == {2*s} ? 1'b0 : f == {2*s+1} ? 1'b1 : y{s};")
                    continue
                x = f"f == {2*s} ? 1'b0 : f == {2*s+1} ? 1'b1 : {x}"
            conn.append(f".{p}({x})")
        cells.append(f"{master} {esc(name)} ({', '.join(conn)});")
    q = {x: s for x, s, p in extra if p == "Q"}
    d = {x: s for x, s, p in extra if p == "D"}
    names = sorted(set(re.findall(r"\((?:[^()]*? : )?(\\\S+ |[A-Za-z_][\w$]*)\)", "\n".join(cells))) | {net(x) for x in info["free_nets"]+info["observed_nets"]})
    names = [x for x in names if not re.fullmatch(r"y\d+", x) and not x.startswith("1'b")]
    top = [f"module cut(input [{n-1}:0] pi, input integer f, output [{len(info['observed_nets'])-1}:0] po);"]
    top += [f"wire {x};" for x in names]
    for k, x in enumerate(info["free_nets"]):
        s = q.get(x)
        top.append(f"assign {net(x)} = "+(f"f == {2*s} ? 1'b0 : f == {2*s+1} ? 1'b1 : " if s is not None else "")+f"pi[{k}];")
    for a, b in re.findall(r"^\s*assign\s+(\S+)\s*=\s*(\S+)\s*;", text, re.M):
        top.append(f"assign {net(a)} = {net(b)};")
    # a D pin fault: the first observed entry of that net is the flop's
    seen = set()
    for k, x in enumerate(info["observed_nets"]):
        s = d.get(x) if x not in seen else None
        seen.add(x)
        top.append(f"assign po[{k}] = "+(f"f == {2*s} ? 1'b0 : f == {2*s+1} ? 1'b1 : " if s is not None else "")+f"{net(x)};")
    (out/"cut.v").write_text("\n".join(top+cells)+"\nendmodule\n")
    faults = sorted({2*s+v for s, v, _ in sample})
    (out/"faults.hex").write_text("".join(f"{f:x}\n" for f in faults))
    m = len(faults)
    (out/"tb.v").write_text(f"""module tb;
reg [{n-1}:0] pat[0:63]; reg [31:0] flt[0:{m-1}]; reg [{n-1}:0] pi; integer f, i, k, lo, hi; wire [{len(info['observed_nets'])-1}:0] po; reg [{len(info['observed_nets'])-1}:0] good;
cut u(pi, f, po);
initial begin $readmemh("patterns.hex", pat); $readmemh("faults.hex", flt); if (!$value$plusargs("lo=%d", lo) || !$value$plusargs("hi=%d", hi)) $finish;
for (k = lo; k < hi; k = k+1) begin f = -1; pi = pat[k]; #1; good = po; if ((^good) === 1'bx) $display("X %0d", k);
for (i = 0; i < {m}; i = i+1) begin f = flt[i]; #1; if ((|(po ^ good)) === 1'b1) $display("D %0d %0d", flt[i], k); end end
$display("DONE %0d %0d", lo, hi); end endmodule
""")
    print(f"cells {len(cells)} nets {len(names)} faults {m}")


def compare(meta, prefix, outputs):
    ram = json.load(open(meta))["ram"]
    want = {2*s+v: w for s, v, w in (map(int, line.split()) for line in open(f"{prefix}.sample"))}
    got, done, x = dict.fromkeys(want, 0), set(), 0
    for o in outputs:
        for line in open(o):
            t = line.split()
            if t and t[0] == "D":
                got[int(t[1])] |= 1 << int(t[2])
            elif t and t[0] == "DONE":
                done |= set(range(int(t[1]), int(t[2])))
            elif t and t[0] == "X":
                x += 1
    assert done == set(range(64)), "patterns missing"
    missing, more = (sum(bin(a[f] & ~b[f]).count("1") for f in want) for a, b in ((want, got), (got, want)))
    hits = sum(bin(w).count("1") for w in want.values())
    ok = hits and not missing and (ram == "x" or not more and not x)
    print(f"VERILOG {'PASS' if ok else 'FAIL'} ram {ram} faults {len(want)} patterns 64 comparisons {64*len(want)} detections {hits} not seen by Icarus {missing} only seen by Icarus {more} patterns with unknown outputs {x}")
    return not ok


if __name__ == "__main__":
    a = sys.argv[1:]
    raise SystemExit(compare(a[1], a[2], a[3:]) if a[0] == "compare" else make(*a[1:4]))
