"""Propose a bijection by s1 flop order. Prove every next-state bit."""
from pathlib import Path
import re
import subprocess

CELL = re.compile(r"^  cell (\$_\w*DFF\w*) (.*?)\n(.*?)^  end\n", re.M | re.S)
PIN = re.compile(r"^    connect \\(\w+) (.+)$", re.M)


def prepare(side, commands):
    script = commands + f"""
opt_clean
write_rtlil {side}_orig.il
dffunmap
write_rtlil {side}_simple.il
"""
    Path(side + ".ys").write_text(script)
    subprocess.run(["yosys", "-ql", side + ".log", side + ".ys"], check=True)
    orig = Path(side + "_orig.il").read_text()
    order = [dict(PIN.findall(body))["Q"] for _, _, body in CELL.findall(orig)]
    assert len(set(order)) == len(order) == 7292
    index = {q: i for i, q in enumerate(order)}
    types = {}
    text = Path(side + "_simple.il").read_text()
    assert "attribute \\init " not in text

    def replace(m):
        kind, _, body = m.groups()
        pins = dict(PIN.findall(body))
        i = index[pins["Q"]]
        assert i not in types and pins["C"] == r"\clk"
        assert kind == "$_DFF_P_" or (kind == "$_DFF_PN1_" and pins["R"] == r"\reset_n")
        assert set(pins) == (set("QDC") if kind == "$_DFF_P_" else set("QDCR"))
        types[i] = kind
        return (f"  wire input {1000+2*i} \\state{i:04d}\n"
                f"  wire output {1001+2*i} \\next{i:04d}\n"
                f"  connect {pins['Q']} \\state{i:04d}\n"
                f"  connect \\next{i:04d} {pins['D']}\n")

    cut = CELL.sub(replace, text)
    assert len(types) == 7292
    Path(side + "_cut.il").write_text(cut)
    return types, order


def build(rtl):
    gold, gate = rtl.split("[collect")[0].split("[gate]")
    a, left = prepare("gold", gold.split("[gold]")[1])
    b, right = prepare("gate", gate)
    assert a == b
    Path("mapping.tsv").write_text("".join(f"next{i:04d}\t{x}\t{y}\n"
                                            for i, (x, y) in enumerate(zip(left, right))))
    return "next%04d" % left.index(r"\u_loader.boot_error")
