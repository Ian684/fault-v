"""xsim 2022.2 ignores INTERCONNECT in an SDF file without a message (found 2026-12-23 with the probe below, runs p1_h2c_sdf_ss_max_control_*).
fold() moves every wire delay into the receiving cell. probe() and probe_result() check in the running simulation that the delays act.
"""
import re

BLOCK = "\n (CELL\n"
TRIPLE = re.compile(r"\((-?\d+(?:\.\d*)?):(-?\d+(?:\.\d*)?):(-?\d+(?:\.\d*)?)\)")


def wires(text, fast):
    """Delay of the wire to every cell pin. Rise and fall are a few ps apart: the larger counts, in the fast corner the smaller."""
    pick = min if fast else max
    return {(m[1], m[2]): pick(float(m[3]), float(m[4] or m[3])) for m in
            re.finditer(r"\(INTERCONNECT \S+ (\S+)/(\w+) \(([\d.]+):[^)]*\)(?: \(([\d.]+):[^)]*\))?\)", text)}


def fold(text, fast):
    """Paths from a pin get its wire delay. Setup and recovery get + data wire - clock wire, hold and removal the opposite."""
    assert not re.search(r"\((SETUPHOLD|RECREM) ", text)
    wire, used = wires(text, fast), [0, 0]

    def cell(block):
        inst, lines = re.search(r"\(INSTANCE (\S+)\)", block), block.split("\n")
        for i, l in enumerate(lines if inst else []):
            io = re.search(r"\(IOPATH (?:\(\w+ (\w+)\)|(\w+)) ", l)
            ck = re.search(r"\((SETUP|HOLD|RECOVERY|REMOVAL) (?:\(\w+ (\w+)\)|(\w+)) (?:\(\w+ (\w+)\)|(\w+)) ", l)
            if io:
                w = wire.get((inst[1], io[1] or io[2]), 0.0)
            elif ck:
                w = wire.get((inst[1], ck[2] or ck[3]), 0.0) - wire.get((inst[1], ck[4] or ck[5]), 0.0)
                w = w if ck[1] in ("SETUP", "RECOVERY") else -w
            else:
                continue
            used[bool(ck)] += 1
            lines[i] = TRIPLE.sub(lambda m: "("+":".join(f"{float(v)+w:.4f}" for v in m.groups())+")", l)
        return "\n".join(lines)
    first, *cells = text.split(BLOCK)
    text = BLOCK.join([first]+[cell(b) for b in cells])
    assert wire and used[0] and used[1], (len(wire), used)
    return text, dict(wire_delays=len(wire), paths_with_wire_delay=used[0], checks_with_wire_delay=used[1])


def probe(netlist, text, fast):
    """Bench code and expected values in ps for the three clock buffers with the longest input wire: rising edge of the driving net to the
    rising edge of the output net = wire delay + cell delay of the (unchanged) SDF file."""
    wire, code, want = wires(text, fast), [], {}
    bufs = re.findall(r"^ sky130_fd_sc_hd__clkbuf_\d+ (clkbuf_\w+) \(\.A\((\w+)\),\s*\.X\((\w+)\)\);", netlist, re.M)
    for i, (n, a, x) in enumerate(sorted(bufs, key=lambda b: -wire[b[0], "A"])[:3]):
        cell = re.search(rf"\(INSTANCE {n}\)\s*\(DELAY\s*\(ABSOLUTE\s*\(IOPATH A X \(([\d.]+):", text)[1]
        want[n] = round(1000*(wire[n, "A"]+float(cell)), 1)
        code += [f"    realtime ta{i} = 0; integer np{i} = 0; always @(posedge dut.{a}) ta{i} = $realtime;",
                 f'    always @(posedge dut.{x}) if (reset_n && np{i} < 1) begin np{i} = 1; $display("PROBE {n} %0.1f ps", ($realtime-ta{i})*1000.0); end']
    assert len(want) == 3
    return "\n".join(code)+"\n", want


def probe_result(log, want):
    """Simulated values, and whether all three equal the SDF file within 2 ps (xsim keeps whole ps)."""
    got = {n: float(v) for n, v in re.findall(r"^PROBE (\S+) ([\d.]+) ps", log, re.M)}
    return got, set(got) == set(want) and all(abs(got[n]-v) <= 2 for n, v in want.items())
