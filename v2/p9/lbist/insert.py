"""Test hardware around the finished H2 netlist: python3 insert.py <s1 netlist> <out.v> [points.json]
Adds the input `test_mode`; with test_mode = 0 the netlist works as before.
- Every SRAM macro becomes sram_dft (dft.v).
- uart_rx and gpio_in come from scan flops in test mode, and the outputs are observed.
- The core reset is active in one of 16 random patterns instead of every second one.
- Test points from points.json: control points (OR forces 1, AND forces 0, each with its own scan flop) and observed nets.
The scan flops of the control points take the observed nets, XORed in groups, at their D inputs.
"""
import json
import re
import sys

src, dst = sys.argv[1:3]
points = json.load(open(sys.argv[3])) if len(sys.argv) > 3 else dict(control=[], observe=[])
text = open(src).read()
head, body = text[:text.index(");") + 2], text[text.index(");") + 2:]
assert text.count("\nmodule ") == 1 and "test_mode" not in text
head = head.replace("module fault_v_asic_top(", "module fault_v_asic_top(test_mode, ")
body = "\n  input test_mode;" + body

n = body.count("  sky130_sram_2kbyte_1rw1r_32x512_8 ")
body = re.sub(r"^  sky130_sram_2kbyte_1rw1r_32x512_8 (\S+ +)\(", r"  sram_dft \1(\n    .test_mode(test_mode),", body, flags=re.M)
assert n == 18 == body.count("  sram_dft ")

for old, new in (("uart_rx", "t_uart_rx"), ("gpio_in[0]", "t_gpio_in[0]"), ("gpio_in[1]", "t_gpio_in[1]")):
    k = body.count(f"({old})")
    assert k, old
    body = body.replace(f"({old})", f"({new})")

start = {}
for m in re.finditer(r"^  sky130_fd_sc_hd__\w+ (\S+) +\(", body, re.M):
    start[m[1].lstrip("\\")] = m.start()
edits = []


def cut(inst, pin, new):
    """Take the net away from its driver pin `inst/pin`; returns the net."""
    a = start[inst]
    b = body.index("\n  );", a)
    m = re.compile(rf"\.{pin}\(([^()]*)\)").search(body, a, b)
    edits.append((m.start(1), m.end(1), new))
    return m[1]


def net_of(inst, pin):
    a = start[inst]
    return re.compile(rf"\.{pin}\(([^()]*)\)").search(body, a, body.index("\n  );", a))[1]


extra, sources = [], 0


def source():
    global sources
    sources += 1
    return f"tp[{sources-1}]"


reset = [i for i, a in start.items() if re.match(r"  sky130_fd_sc_hd__dfstp_\d+ ", body[a:a + 40]) and "reset_pipe[2] )" in body[a:a + 200]]
assert len(reset) == 1, reset
net = cut(reset[0], "Q", "cp_reset")
extra.append(f"  wire cp_reset;\n  assign {net} = cp_reset & ~(test_mode & ~({source()} & {source()} & {source()}));")
extra.append(f"  wire t_uart_rx = test_mode ? {source()} : uart_rx;\n  wire [1:0] t_gpio_in = test_mode ? {{{source()}, {source()}}} : gpio_in;")
seen = [f"{p}[{i}]" for p, w in (("gpio_out", 4), ("debug_status", 32), ("fault_pc", 32), ("fault_addr", 32)) for i in range(w)] + ["uart_tx", "running", "boot_error"]
taken = {}
for i, (pin, kind) in enumerate(points["control"]):
    inst, p = pin.rsplit("/", 1)
    assert pin not in taken, pin
    taken[pin] = f"cp_{i}"
    net = cut(inst, p, f"cp_{i}")
    gate = f"cp_{i} | (test_mode & {source()})" if kind == "or" else f"cp_{i} & ~(test_mode & {source()})"
    extra.append(f"  wire cp_{i};\n  assign {net} = {gate};")
for pin in points["observe"]:
    seen.append(taken.get(pin) or net_of(*pin.rsplit("/", 1)))
for a, b, new in sorted(edits, reverse=True):
    body = body[:a] + new + body[b:]
flops = max(sources, -(-len(seen) // 4))
groups = [" ^ ".join(seen[i::flops]) or "1'b0" for i in range(flops)]
extra.append(f"  (* keep *) reg [{flops-1}:0] tp;\n  always @(posedge clk) tp <= {{{flops}{{test_mode}}}} & {{" + ",\n    ".join(reversed(groups)) + "};")
end = body.rindex("endmodule")
# declarations first: some of the nets are used before the end of the module
decl = "\n".join(x for x in extra if x.startswith("  (* keep"))
open(dst, "w").write(head + body[:end] + decl + "\n" + "\n".join(x for x in extra if not x.startswith("  (* keep")) + "\nendmodule\n")
print(json.dumps(dict(sram=n, control=len(points["control"]), observe=len(points["observe"]), outputs_observed=103, flops=flops + 32 * n)))
