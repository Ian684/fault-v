"""Edits that turn the assembled frame into user_project_wrapper.v: its logic, its constants and the wires to the block pins.

plan.py <in.def> <after> <core edit.def> <names.json> <ops.json>       run in order by ../flow/eco_c4j.py

Logic (rtl/user_project_wrapper.v): reset_n = ~wb_rst_i; release_pipe[3:0] shifts in 1 and is cleared by wb_rst_i; active =
release_pipe[3]; la_data_out = active ? {trap_cause, fault_addr, fault_pc, debug_status} : 0; io_oeb = active ? pattern : all 1.
Every long net is a chain of sections of at most 3 mm: met4 down a side margin, met3 along the bottom or top margin, a buffer in
the core rows between two sections. The trunks come first, then the cells reach them with short wires ("far").
"""
from collections import Counter
import json
import re
import sys

wrap, after, core, names, out = sys.argv[1:6]
HD = "sky130_fd_sc_hd__"
info = json.load(open(names))
DX, DY = info["offset"]
W, H = 2920000, 3520000


def pins(path, dx=0, dy=0):
    pos, name, live = {}, None, False
    for line in open(path):
        if line.startswith("PINS "): live = True
        elif line.startswith("END PINS"): break
        elif live:
            p = line.split()
            if line.startswith("    - "): name = p[1]
            if "PLACED" in p or "FIXED" in p: pos[name] = (int(p[3])+dx, int(p[4])+dy)
    return pos


port, old = pins(wrap), pins(core, DX, DY)
driver, live = {}, False
for line in open(wrap):
    if line.startswith("NETS "): live = True
    if live and line.startswith("    - "):
        for a, b in re.findall(r"\( (\S+) (\S+) \)", line.split(" + ")[0]):
            if b in ("X", "Y", "Q", "LO", "HI"): driver[line.split()[1]] = (a.replace("\\", ""), b)
leaf = {}
for line in open(after):
    m = re.match(r"(.*) (\S+) \{(-?\d+) (-?\d+)\} \S+$", line)
    if not m: break
    k = re.match(r"clkbuf_leaf_(\d+)_clk_regs$", m[1])
    if k: leaf[int(k[1])] = (int(m[3]), int(m[4]))
ops, count = [], Counter()
SIDE = {"W": (9500, 62000), "E": (2857500, 2910500)}
EDGE = {"S": (3400, 85000), "N": (3434500, 3510000)}
SPAN = {"W": (3000, 88000), "E": (2832000, 2918000), "S": (500, 88000), "N": (3431000, 3519500)}
new = lambda *n: ops.extend(["net", x] for x in n)
cell = lambda name, master, x, y, links, reach=60000: ops.append(["cell", name, HD+master, x, y, reach, links])
join = lambda net, x0, y0, x1, y1: ops.append(["join", net, [max(0, x0), max(0, y0), min(W, x1), min(H, y1)]])


def V(net, side, y0, y1):
    """Vertical trunk; reaches the whole bottom or top margin when it ends there."""
    lo, hi = SIDE[side]
    ops.append(["trunk", net, [[3, lo, hi], [1, lo, hi]], EDGE["S"][0] if y0 == "S" else y0, EDGE["N"][1] if y1 == "N" else y1])


def H_(net, edge, x0, x1, layers=(2,)):
    lo, hi = EDGE[edge]
    x0, x1 = SIDE["W"][0] if x0 == "W" else x0, SIDE["E"][1] if x1 == "E" else x1
    ops.append(["trunk", net, [[l, lo, hi] for l in layers], min(x0, x1), max(x0, x1)])


def corner(net, side, edge):
    a, b = SPAN[side], SPAN[edge]
    join(net, a[0], b[0], a[1], b[1])


def at_pin(net, p, pos=None):
    """Join the trunk to a block pin, or to the wire of an old core pin."""
    x, y = pos or port[p]
    if x < 20000 and 3000 < y < H-3000: join(net, 0, y-5000, 88000, y+5000)
    elif x > W-20000 and 3000 < y < H-3000: join(net, 2832000, y-5000, W, y+5000)
    elif y < 20000: join(net, x-5000, 0, x+5000, 88000)
    else: join(net, x-5000, 3431000, x+5000, H)


def buf(a, x, at, master="buf_12"):
    """Buffer near a point of the core edge."""
    count["buf"] += 1
    px, py = min(max(at[0], 92000), 2820000), min(max(at[1], 90000), 3426000)
    cell(f"wrap_buf_{count['buf']}", master, px, py, [["A", a, "far"], ["X", x, "far"]])


tasks = []  # cells after all trunks
later = lambda f, *a: tasks.append((f, a))
la, inner = info["la"], info["inner"]
const = {i: driver[la[str(i)]] for i in range(128) if driver[la[str(i)]][1] in ("LO", "HI")}
assert all(b == "LO" for _, b in const.values())
bits = [i for i in range(128) if i not in const]
pin_of = {**{i: f"debug_status[{i}]" for i in range(32)}, **{32+i: f"fault_pc[{i}]" for i in range(32)},
          **{64+i: f"fault_addr[{i}]" for i in range(32)}, **{96+i: f"trap_cause[{i}]" for i in range(32)}}
LX = {i: port[f"la_data_out[{i}]"][0] for i in range(128)}
sink = {}
for i in sorted(bits, key=lambda i: (i//32 == 1, i)):  # fault_pc last: the shortest side wires
    a, b, src, at = f"wrap_la{i}_a", f"wrap_la{i}_b", la[str(i)], old[pin_of[i]]
    new(a)
    if i//32 == 1:  # east pin, one section
        V(a, "E", "S", at[1]+4000); corner(a, "E", "S"); H_(a, "S", LX[i]-6000, "E")
        sink[i] = a
    else:
        new(b)
        sink[i] = b
        side = "W" if i < 32 else "E"
        mid = 1750000 if i < 32 else 1400000 if i < 96 else 2200000
        mid += (i % 32-16)*15000
        if i//32 == 2: V(a, side, mid-25000, at[1]+4000)
        else:
            V(a, side, mid-25000, "N"); H_(a, "N", at[0], "W" if side == "W" else "E") if side == "E" else H_(a, "N", "W", at[0]); corner(a, side, "N")
        V(b, side, "S", mid+25000); corner(b, side, "S")
        H_(b, "S", LX[i]-6000, "E") if side == "E" else H_(b, "S", "W", LX[i]+6000)
        later(buf, a, b, (0 if side == "W" else W, mid))
    later(buf, src, a, at)
# ---- Wishbone: inputs straight, outputs through a buffer
wb = [p for p in port if re.match("wbs_(dat_i|adr_i|sel_i|we_i|stb_i|cyc_i)", p)]
for p in sorted(wb, key=lambda p: -abs(port[p][0]-old[p][0])):
    H_(p, "S", port[p][0], old[p][0], (2,) if "dat" in p else (2, 0)); at_pin(p, p); at_pin(p, p, old[p])
for p in [f"wbs_dat_o[{i}]" for i in range(32)]+["wbs_ack_o"]:
    H_(p, "S", port[p][0], old[p][0]); at_pin(p, p)
    later(buf, "core_"+p.replace("[", "_").replace("]", ""), p, old[p])
# ---- clock and reset
V("wb_clk_i", "W", 1500, old["clk"][1]+3000); join("wb_clk_i", 0, 0, 20000, 88000); at_pin("wb_clk_i", None, old["clk"])  # the trunk lies outside the box of at_pin
k = 24  # clock leaf of r97 at the west edge, next to the reset wire, with free flop sites around it
cx, cy = leaf[k]
V("reset_n", "W", "S", old["reset_n"][1]+3000); corner("reset_n", "W", "S"); at_pin("reset_n", None, old["reset_n"]); H_("reset_n", "S", "W", 150000)
later(cell, "wrap_rst_inv", "inv_8", 92000, 92000, [["A", "wb_rst_i", "far"], ["Y", "reset_n", "far"]])
# ---- release pipe on a leaf of the core's clock tree
new("wrap_one", "wrap_q0", "wrap_q1", "wrap_q2", "wrap_active", "wrap_active_a", "wrap_active_b", "wrap_oeb_a", "wrap_oeb_b", "wrap_oeb_c", "wrap_oeb_d", "wrap_oeb_n")
for n in ("wrap_one", "wrap_q0", "wrap_q1", "wrap_q2", "wrap_active", "wrap_oeb_n"): V(n, "W", cy-50000, cy+50000)
later(cell, "wrap_tie", "conb_1", cx, cy, [["HI", "wrap_one", "far"]])
d = "wrap_one"
for i in range(4):
    q = f"wrap_q{i}" if i < 3 else "wrap_active"
    later(cell, f"wrap_release_{i}", "dfrtp_1", cx, cy, [["CLK", f"clknet_leaf_{k}_clk_regs", "far"], ["D", d, "far"], ["RESET_B", "reset_n", "far"], ["Q", q, "far"]], 45000)
    d = q
later(cell, "wrap_active_buf", "buf_12", cx, cy, [["A", "wrap_active", "far"], ["X", "wrap_active_a", "far"]])
later(cell, "wrap_oeb_inv", "inv_2", cx, cy, [["A", "wrap_active", "far"], ["Y", "wrap_oeb_n", "far"]])
later(cell, "wrap_oeb_buf", "buf_12", cx, cy, [["A", "wrap_oeb_n", "far"], ["X", "wrap_oeb_a", "far"]])
# ---- logic analyser outputs: clamped until release; constant bits are tied at the pin
groups = [bits[i:i+13] for i in range(0, len(bits), 13)]
HALF = 1450000  # x of the second buffer of the two release signals
V("wrap_active_a", "W", "S", cy+30000); corner("wrap_active_a", "W", "S"); H_("wrap_active_a", "S", "W", HALF+25000)
H_("wrap_active_b", "S", HALF-25000, LX[groups[-1][0]]+100000)
later(buf, "wrap_active_a", "wrap_active_b", (HALF, 0))
for g, group in enumerate(groups):
    n = f"wrap_active_{g}"
    new(n)
    H_(n, "S", LX[group[0]]-15000, min(LX[group[-1]]+15000, SIDE["E"][1]))
    x = LX[group[len(group)//2]]
    later(cell, f"wrap_active_buf_{g}", "buf_8", x, 95000, [["A", "wrap_active_a" if x < HALF else "wrap_active_b", "far"], ["X", n, "far"]])
    for i in group:
        later(cell, f"wrap_la_{i}", "and2_4", min(LX[i], 2822000), 95000, [["X", f"la_data_out[{i}]", "far"], ["A", sink[i], "far"], ["B", n, "far"]])
for i, (c, _) in const.items():
    later(cell, f"wrap_la_{i}", "conb_1", min(LX[i], 2822000), 95000, [["LO", f"la_data_out[{i}]", "far"]])
    ops.append(["remove", c])
ops.append(["remove", driver[inner["trap_seen"]][0]])
# ---- pads driven by the core: chains of sections around the core
S_, E_, N_ = "S", "E", "N"


def chain(src, dst, steps):
    """steps: (trunk calls of one section, place of the buffer that drives it); the last section ends on dst."""
    prev = src
    for j, (draw, at) in enumerate(steps):
        n = dst if j == len(steps)-1 else f"wrap_{re.sub('[^a-z0-9]', '', dst)}_{j}"
        if n != dst: new(n)
        draw(n)
        later(buf, prev, n, at)
        prev = n


def path(*parts):
    def draw(n):
        for f, *a in parts: f(n, *a)
    return draw


py = lambda p: port[p][1]
px = lambda p: port[p][0]
R1, R2 = 2050000, 1200000       # bottom buffer, east buffer
for i, k_ in enumerate((12, 13, 14, 15)):  # gpio_out: bottom, east margin up
    q, o = f"gpio_out[{i}]", f"io_out[{k_}]"
    last = [(V, "E", R2-25000+60000*i, py(o)+3000)] if k_ < 15 else [(V, "E", R2-25000+60000*i, "N"), (corner, "E", "N"), (H_, "N", px(o), "E")]
    chain(inner[q], o, [
        (path((H_, "S", old[q][0], R1+60000*i+25000)), old[q]),
        (path((H_, "S", R1+60000*i-25000, "E"), (corner, "E", "S"), (V, "E", "S", R2+60000*i+25000)), (R1+60000*i, 0)),
        (path(*last, (at_pin, o)), (W, R2+60000*i))])
o = "io_out[9]"  # uart_tx: west margin up, top, east margin down
chain(inner["uart_tx"], o, [
    (path((V, "W", old["uart_tx"][1]-3000, "N"), (corner, "W", "N"), (H_, "N", "W", 625000)), old["uart_tx"]),
    (path((H_, "N", 575000, 2525000)), (600000, H)),
    (path((H_, "N", 2475000, "E"), (corner, "E", "N"), (V, "E", py(o)-3000, "N"), (at_pin, o)), (2500000, H))])
for q, o in (("running", "io_out[16]"), ("boot_error", "io_out[17]")):
    chain(inner[q], o, [
        (path((V, "W", old[q][1]-3000, "N"), (corner, "W", "N"), (H_, "N", "W", 725000)), old[q]),
        (path((H_, "N", 675000, px(o)), (at_pin, o)), (700000, H))])
for i, (p, q) in enumerate((("io_in[8]", "uart_rx"), ("io_in[10]", "gpio_in[0]"), ("io_in[11]", "gpio_in[1]"))):  # pad inputs: east margin down, bottom
    n = "core_"+re.sub("[^a-z0-9_]", "", q)
    B = 2300000+60000*i
    first = f"wrap_{re.sub('[^a-z0-9]', '', p)}_0"
    new(first, first+"b")
    V(first, "E", "S", py(p)+4000); corner(first, "E", "S"); H_(first, "S", B-25000, "E")
    later(buf, p, first, (W, py(p)))
    if q == "uart_rx":
        H_(first+"b", "S", 275000, B+25000)
        new(first+"c")
        H_(first+"c", "S", "W", 325000); corner(first+"c", "W", "S"); V(first+"c", "W", "S", old[q][1]+3000)
        later(buf, first+"b", first+"c", (300000, 0))
        later(buf, first+"c", inner[q], old[q])
    else:
        H_(first+"b", "S", 60000, B+25000)
        later(buf, first+"b", inner[q], (92000, 90000))
    later(buf, first, first+"b", (B, 0))
# ---- pad enables and constants
outputs = [9, *range(12, 18)]
V("wrap_oeb_a", "W", "S", cy+30000); corner("wrap_oeb_a", "W", "S"); H_("wrap_oeb_a", "S", "W", HALF+25000)
H_("wrap_oeb_b", "S", HALF-25000, "E"); corner("wrap_oeb_b", "E", "S"); V("wrap_oeb_b", "E", "S", 1025000)
V("wrap_oeb_c", "E", 975000, "N"); corner("wrap_oeb_c", "E", "N"); H_("wrap_oeb_c", "N", 2675000, "E")
H_("wrap_oeb_d", "N", px("io_oeb[17]")-20000, 2725000)
later(buf, "wrap_oeb_a", "wrap_oeb_b", (HALF, 0))
later(buf, "wrap_oeb_b", "wrap_oeb_c", (W, 1000000))
later(buf, "wrap_oeb_c", "wrap_oeb_d", (2700000, H))
for i in range(38):
    (ax, ay), (bx, by) = port[f"io_out[{i}]"], port[f"io_oeb[{i}]"]
    clip = lambda x, y: (min(max(x, 92000), 2824000), min(max(y, 92000), 3426000))
    if i in outputs:
        later(cell, f"wrap_oeb_{i}", "buf_4", *clip(bx, by), [["X", f"io_oeb[{i}]", "far"], ["A", "wrap_oeb_c" if bx > 2640000 or by < 3400000 else "wrap_oeb_d", "far"]])
    else:
        later(cell, f"wrap_out_{i}", "conb_1", *clip(ax, ay), [["LO", f"io_out[{i}]", "far"]])
        later(cell, f"wrap_oeb_{i}", "conb_1", *clip(bx, by), [["HI", f"io_oeb[{i}]", "far"]])
for i in range(3): later(cell, f"wrap_irq_{i}", "conb_1", 2824000, 95000, [["LO", f"user_irq[{i}]", "far"]])
order = {"net": 0, "remove": 1, "trunk": 2, "join": 3}
ops.sort(key=lambda o: order[o[0]])  # stable: every trunk before the first corner
for f, a in tasks: f(*a)
json.dump(ops, open(out, "w"))
print(len(ops), Counter(o[0] for o in ops), "clock leaf", k, leaf[k], "LA bits", len(bits), "groups", len(groups))
