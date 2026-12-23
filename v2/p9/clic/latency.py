"""Interrupt latency on the whole SoC: H2T with its PLIC and nesting in software against the CLIC variant.
  python3 -I latency.py <work> <H2T simulator> <CLIC simulator>        (WSL)   writes latency.json

One main program and two pieces of work, the same in all versions: `high` clears the GPIO change flag, `low` takes a stream word and
counts 60 times. All handlers save what they use and let a higher level in. Versions:
  plic     H2T: one trap entry, claim, threshold raised to the priority of the source, jump table, complete, next claim
  mnxti    CLIC: one trap entry, mnxti picks the next interrupt, jump table
  vector   CLIC: hardware vectoring, each source has its own handler
Latency = cycles from the level of the source to the retirement of the first instruction of its work, over 41 arrival times.
"""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cosim"))
from asm import Asm  # noqa: E402

MSTATUS, MIE, MTVEC, MEPC, MCAUSE = 0x300, 0x304, 0x305, 0x341, 0x342
HIGH, LOW = {"plic": 7, "clic": 23}, {"plic": 3, "clic": 19}


def work(a, name):
    a.label(name)
    if name == "high":
        a.li(5, 0x20000208)
        a.addi(6, 0, 3)
        a.sw(6, 0, 5)
    else:
        a.li(5, 0x20002000)
        a.lw(6, 0, 5)
        a.addi(6, 0, 60)
        a.label("count")
        a.addi(6, 6, -1)
        a.bne(6, 0, "count")
    a.label(name + " end")


def save(a, regs, csrs):
    a.addi(2, 2, -32)
    for i, r in enumerate(regs):
        a.sw(r, 4 * i, 2)
    for i, n in enumerate(csrs):
        a.csrrs(5, n, 0)
        a.sw(5, 16 + 4 * i, 2)


def restore(a, regs, csrs):
    for i, n in enumerate(csrs):
        a.lw(5, 16 + 4 * i, 2)
        a.csrrw(0, n, 5)
    for i, r in enumerate(regs):
        a.lw(r, 4 * i, 2)
    a.addi(2, 2, 32)
    a.mret()


def plic(a):
    a.label("trap")
    save(a, (5, 6, 7, 10), (MEPC, MSTATUS))
    a.lui(7, 0x0c200000)
    a.label("next")
    a.lw(10, 4, 7)                       # claim
    a.beq(10, 0, "out")
    a.lw(5, 0, 7)
    a.sw(5, 24, 2)                       # old threshold
    a.slli(10, 10, 2)                    # 4 * id: offset of its priority and of its jump
    a.lui(6, 0x0c000000)
    a.add(6, 6, 10)
    a.lw(6, 0, 6)
    a.sw(6, 0, 7)                        # threshold = priority of this source
    a.csrrsi(0, MSTATUS, 8)
    a.li(6, "jump")
    a.add(6, 6, 10)
    a.jalr(0, 6)
    for name in ("high", "low"):
        work(a, name)
        a.csrrci(0, MSTATUS, 8)
        a.lw(5, 24, 2)
        a.sw(5, 0, 7)
        a.srli(10, 10, 2)
        a.sw(10, 4, 7)                   # complete
        a.j("next")
    a.label("out")
    restore(a, (5, 6, 7, 10), (MEPC, MSTATUS))
    a.label("jump")
    for i in range(9):
        a.j({7: "high", 3: "low"}.get(i, "bad"))
    a.label("bad")
    a.ebreak()


def plic_setup(a):
    a.li(5, "trap")
    a.csrrw(0, MTVEC, 5)
    for address, v in ((0x0c000000 + 28, 5), (0x0c000000 + 12, 2), (0x0c002000, 1 << 7 | 1 << 3)):
        a.li(5, address)
        a.li(6, v)
        a.sw(6, 0, 5)
    a.li(5, 0x800)
    a.csrrw(0, MIE, 5)


def mnxti(a):
    a.align(64)
    a.label("trap")
    save(a, (5, 6, 10), (MEPC, MCAUSE))
    a.csrrsi(10, 0x345, 8)
    a.beq(10, 0, "out")
    a.label("next")
    a.jalr(0, 10)                        # these table entries hold jumps
    for name in ("high", "low"):
        work(a, name)
        a.csrrsi(10, 0x345, 8)
        a.bne(10, 0, "next")
        if name == "high":
            a.j("out")
    a.label("out")
    a.csrrci(0, MSTATUS, 8)
    restore(a, (5, 6, 10), (MEPC, MCAUSE))
    a.align(128)
    a.label("table")
    for i in range(32):
        a.j({23: "high", 19: "low"}.get(i, "bad"))
    a.label("bad")
    a.ebreak()


def vector(a):
    a.align(64)
    a.label("trap")
    a.ebreak()
    for name in ("high", "low"):
        a.label("enter " + name)
        save(a, (5, 6), (MEPC, MCAUSE))
        a.csrrsi(0, MSTATUS, 8)
        work(a, name)
        a.csrrci(0, MSTATUS, 8)
        restore(a, (5, 6), (MEPC, MCAUSE))
    a.align(128)
    a.label("table")
    for i in range(32):
        a.address({23: "enter high", 19: "enter low"}.get(i, "trap"))


def clic_setup(a, vectored):
    a.csrrwi(0, 0x7c1, 1)
    a.li(5, "table")
    a.csrrw(0, 0x307, 5)
    a.li(5, "trap")
    a.ori(5, 5, 3)
    a.csrrw(0, MTVEC, 5)
    for select, reg, v in ((0x14a0, 0x351, 8), (0x1005, 0x351, 0x5f000000), (0x1004, 0x351, 0x2f000000), (0x1005, 0x352, vectored << 24),
                           (0x1004, 0x352, vectored << 24), (0x1400, 0x352, 1 << 23 | 1 << 19)):
        a.li(5, select)
        a.csrrw(0, 0x350, 5)
        a.li(5, v)
        a.csrrw(0, reg, 5)


VERSIONS = {"plic": (plic, plic_setup), "mnxti": (mnxti, lambda a: clic_setup(a, 0)), "vector": (vector, lambda a: clic_setup(a, 1))}


def program(version, together):
    a = Asm()
    a.j("start")
    handler, setup = VERSIONS[version]
    handler(a)
    a.label("start")
    a.li(2, 0x10001000)
    a.csrrwi(0, 0x7c0, 0)
    setup(a)
    a.li(8, 0x20000200)
    a.addi(9, 0, 1)
    a.addi(4, 0, 200)
    if not together:
        a.csrrsi(0, MSTATUS, 8)
    a.sw(9, 0, 8)                        # gpio_out[0] = 1: the bench starts
    if together:                         # both sources are up before interrupts are enabled
        for _ in range(12):
            a.addi(3, 3, 1)
        a.csrrsi(0, MSTATUS, 8)
    a.label("main")
    a.addi(3, 3, 1)
    a.addi(4, 4, -1)
    a.bne(4, 0, "main")
    a.label("main end")
    a.csrrci(0, MSTATUS, 8)
    a.csrrwi(0, 0x7c0, 1)
    a.ebreak()
    return a


def runs(sim, work_dir, version):
    """Case -> list of (labels, events) over the arrival times."""
    cases = {"single": [(20 + d, -1, False) for d in range(41)], "single low": [(-1, 20 + d, False) for d in range(41)],
             "preempt": [(330 + d, 20, False) for d in range(41)], "together": [(5, 5 + d % 3, True) for d in range(3)]}
    work_dir.mkdir(parents=True, exist_ok=True)
    lines, order = [], []
    images = {}
    for together in (False, True):
        a = images[together] = program(version, together)
        (work_dir / f"{together}.hex").write_text("\n".join(f"{w:08x}" for w in a.words()) + "\n")
    for case, list_ in cases.items():
        for dg, ds, together in list_:
            lines.append(f"{together}.hex {len(images[together].code)} {dg} {ds} 20000")
            order.append((case, images[together].labels))
    (work_dir / "runs.txt").write_text("\n".join(lines) + "\n")
    out = subprocess.run([sim], cwd=work_dir, capture_output=True, text=True, timeout=600)
    parts = out.stdout.split("BEGIN\n")[1:]
    assert len(parts) == len(order), out.stdout[-500:] + out.stderr[-500:]
    result = {c: [] for c in cases}
    for (case, labels), text in zip(order, parts):
        assert "END 1 9" in text, (version, case, text[-300:])
        result[case].append((labels, [x.split() for x in text.splitlines()]))
    return result


def measure(result):
    def stat(v):
        return {"min": min(v), "mean": round(sum(v) / len(v), 1), "max": max(v)}

    def rise(ev, bit):
        return next(int(e[1]) for e in ev if e[0] == "L" and e[2][bit] == "1")

    def first(ev, pc, after=0):
        return next(int(e[1]) for e in ev if e[0] == "R" and int(e[2], 16) == pc and int(e[1]) >= after)

    def last_before(ev, pc, before):
        return [int(e[1]) for e in ev if e[0] == "R" and int(e[2], 16) == pc and int(e[1]) < before][-1]
    out = {}
    for case, bit, name in (("single", 0, "high"), ("single low", 1, "low"), ("preempt", 0, "high")):
        out[case] = stat([first(ev, l[name]) - rise(ev, bit) for l, ev in result[case]])
    for l, ev in result["preempt"]:                                         # it really came in the middle of `low`
        assert first(ev, l["low"]) < first(ev, l["high"]) < first(ev, l["low end"])
    chain = []
    for l, ev in result["together"]:
        assert first(ev, l["high"]) < first(ev, l["low"])
        chain.append(first(ev, l["low"]) - last_before(ev, l["high end"] - 4, first(ev, l["low"])))
    out["chain"] = stat(chain)
    cost = []
    for l, ev in result["single"]:
        inside = [int(e[1]) for e in ev if e[0] == "R" and not l["main"] <= int(e[2], 16) < l["main end"]]
        inside = [c for c in inside if rise(ev, 0) <= c < first(ev, l["main end"])]
        busy = first(ev, l["high end"] - 4) - first(ev, l["high"])
        before = max(int(e[1]) for e in ev if e[0] == "R" and int(e[1]) < inside[0])
        cost.append(inside[-1] - before - busy)
    out["whole interrupt without its work"] = stat(cost)
    return out


def main():
    work_dir, h2t, clic = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    res = {v: measure(runs(h2t if v == "plic" else clic, work_dir / v, v)) for v in VERSIONS}
    res["pass"] = True
    (work_dir / "latency.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
