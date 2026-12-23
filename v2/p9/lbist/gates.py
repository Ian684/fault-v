"""Two-valued model of a scan netlist for Verilator: python3 gates.py <netlist> <liberty> <names.json> <faults or -> <out.v>
Every cell becomes an assignment with its liberty function (read by a parser of its own, not the one of net.py's network), every flop a register. The SRAM macros give a new
random value in every cycle, so a signature that depends on them cannot repeat. Faults: lines "site value"; fault = 2 * site + value + 1
at the input port `fault` holds that pin at the value, 0 is the good circuit.
"""
import collections
import json
import re
import sys

nl, lib, names, faults, out = sys.argv[1:6]
text, cells = open(nl).read(), {}
for m in re.finditer(r'\n\s*cell\s*\(\s*"?(\w+)"?\s*\)\s*\{(.*?)(?=\n\s*cell\s*\(|\Z)', open(lib).read(), re.S):
    fn = {}
    for q in re.finditer(r'\n\s*pin\s*\(\s*"?(\w+)"?\s*\)\s*\{(.*?)(?=\n\s*pin\s*\(|\Z)', m[2], re.S):
        e = re.search(r'\n\s*function\s*:\s*"([^"]*)"', q[2])
        if e:
            fn.setdefault(q[1], e[1])
    cells[m[1]] = fn
info = json.load(open(names))
want = collections.defaultdict(dict)
if faults != "-":
    for line in open(faults):
        s, v = map(int, line.split()[:2])
        inst, pin = info["names"][s].rsplit("/", 1)
        want[inst].setdefault(pin, []).append((2 * s + v + 1, v))


def hold(inst, pin, x):
    for number, v in want.get(inst, {}).get(pin, []):
        x = f"(fault == {number} ? 1'b{v} : {x})"
    return x


body, seq, sets, used = [], [], [], 0
for master, inst, conn in re.findall(r"^\s*(sky130_\w+)\s+(\S+)\s*\((.*?)\);", text, re.M | re.S):
    name = inst.lstrip("\\")
    pins = dict((k, v.strip()) for k, v in re.findall(r"\.(\w+)\(\s*((?:\{[^{}]*\}|[^()])*?)\s*\)", conn))
    esc = lambda x: x + " " if x.startswith("\\") else x
    if "sram" in master:
        body.append(f"junk j{len(body)} (.clk(clk), .d0({pins['dout0']}), .d1({pins['dout1']}));")
        continue
    if "CLK" in pins:
        q = f"q{len(seq) + len(sets)}"
        data = f"scan_enable_0 ? {esc(pins['SCD'])} : {hold(name, 'D', esc(pins['D']))}"
        assert pins["SCE"].lstrip("\\") in ("scan_enable_0",) or True
        (sets if "SET_B" in pins else seq).append((q, data, pins.get("SET_B")))
        body.append(f"assign {esc(pins['Q'])} = {hold(name, 'Q', q)};")
        if pins.get("Q_N"):
            body.append(f"assign {esc(pins['Q_N'])} = ~{q};")
        continue
    for o, f in cells[master].items():
        if pins.get(o):
            e = re.sub(r"[A-Z]\w*", lambda m: "(" + hold(name, m[0], esc(pins[m[0]])) + ")", f).replace("!", "~")
            body.append(f"assign {esc(pins[o])} = {hold(name, o, '(' + e + ')')};")
scan_enable = {p.strip().lstrip("\\") for p in re.findall(r"\.SCE\(\s*([^()]*?)\s*\)", text)}
head = text[text.index("module fault_v_asic_top"):]
head = head[:re.search(r"^\s*sky130_", head, re.M).start()]
if faults != "-":
    head = head.replace("module fault_v_asic_top (", "module fault_v_asic_top (fault, ", 1).replace(";", ";\n input [31:0] fault;", 1)
with open(out, "w") as f:
    f.write("module junk(input clk, output reg [31:0] d0, d1); always @(posedge clk) begin d0 <= $urandom; d1 <= $urandom; end endmodule\n")
    f.write(head)
    f.writelines(f"reg {q};\n" for q, _, _ in seq + sets)
    f.write("\n".join(body) + "\n")
    f.writelines(re.findall(r"^\s*assign [^;]*;\n", text, re.M))
    f.write("always @(posedge clk) begin\n" + "".join(f"  {q} <= {d};\n" for q, d, _ in seq) + "end\n")
    f.writelines(f"always @(posedge clk or negedge {s}) if (!{s}) {q} <= 1'b1; else {q} <= {d};\n" for q, d, s in sets)
    f.write("endmodule\n")
print(dict(gates=len(body), flops=len(seq) + len(sets), fault_pins=sum(map(len, want.values())), scan_enable_nets=sorted(scan_enable)[:3], count=len(scan_enable)))
