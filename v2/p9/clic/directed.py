"""Directed CLIC cases with results written by hand: python3 -I directed.py <CLIC simulator folder>   (WSL)

Every handler writes 2*id when its work starts and 2*id + 1 when it ends, the main program writes its own marks (100 and up). The
expected log below follows from the CLIC text, not from the model; model and core must both produce it (the model checks every store
of the core, so its memory is the memory of the core).
"""
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "cosim")]
import lockstep  # noqa: E402
from asm import Asm  # noqa: E402

RAM, DEV, LOG = 0x10000000, 0x40000000, 0x10000100
UP, DOWN = 0x200, 0x204
MIE, IP, IE = 8, 0x351, 0x352


class Case(Asm):
    """x26 log pointer, x27 devices, x29 stack; x5-x7 work"""

    def __init__(self, vectored, ctl, edge=(), negative=(), nlbits=8, enable=None, hook=None, table="table"):
        super().__init__()
        self.hook = hook or {}
        self.j("start")
        self.align(64)
        self.label("base")
        self.enter()
        self.bge(5, 0, "exception")
        self.andi(6, 5, 31)
        self.handler()
        self.label("exception")
        self.slli(6, 5, 1)
        self.srli(6, 6, 31)                          # minhv
        self.sw(6, 0, 26)
        self.csrrs(6, 0x341, 0)
        self.sw(6, 4, 26)
        self.andi(6, 5, 31)
        self.sw(6, 8, 26)
        self.addi(26, 26, 12)
        self.csrrwi(0, 0x7c1, 0)
        self.csrrwi(0, 0x7c0, 1)
        self.ebreak()
        for i in vectored:
            self.label(f"v{i}")
            self.enter()
            self.addi(6, 0, i)
            self.handler(i)
        self.align(128)
        self.label("table")
        for i in range(32):
            self.address(f"v{i}" if i in vectored else "base")
        self.label("start")
        self.li(26, LOG)
        self.li(27, DEV)
        self.li(29, RAM + 0x1000)
        self.csrrwi(0, 0x7c0, 0)
        self.csrrwi(0, 0x7c1, 1)
        self.li(5, table)
        self.csrrw(0, 0x307, 5)
        self.li(5, "base")
        self.ori(5, 5, 3)
        self.csrrw(0, 0x305, 5)
        for i, v in ctl.items():
            self.select(0x1000 + i // 4)
            self.li(5, v << 8 * (i % 4))
            self.csrrs(0, 0x351, 5)
            self.li(5, ((i in vectored) | (i in edge) << 1 | (i in negative) << 2) << 8 * (i % 4))
            self.csrrs(0, 0x352, 5)
        self.select(0x14a0)
        self.csrrwi(0, 0x351, nlbits)
        self.select(0x1400)
        self.csrrwi(0, IP, 0)
        self.li(5, sum(1 << i for i in (ctl if enable is None else enable)))
        self.csrrw(0, IE, 5)

    def select(self, v):
        self.li(5, v)
        self.csrrw(0, 0x350, 5)

    def line(self, where, *ids):
        self.li(7, sum(1 << i for i in ids))
        self.sw(7, where, 27)

    def mark(self, v):
        self.addi(7, 0, v)
        self.sw(7, 0, 26)
        self.addi(26, 26, 4)

    def enter(self):
        self.addi(29, 29, -32)
        for i in range(3):
            self.sw(5 + i, 4 * i, 29)
        self.csrrs(5, 0x341, 0)
        self.sw(5, 12, 29)
        self.csrrs(5, 0x342, 0)
        self.sw(5, 16, 29)

    def handler(self, i=None):
        """x6 = id: log 2*id, higher levels allowed, hook of the case, line down, log 2*id + 1, back"""
        self.slli(7, 6, 1)
        self.sw(7, 0, 26)
        self.addi(26, 26, 4)
        self.csrrsi(0, 0x300, MIE)
        self.sw(6, 20, 29)
        if i in self.hook:
            self.hook[i](self)
        self.lw(6, 20, 29)
        self.addi(7, 0, 1)
        self.sll(7, 7, 6)
        self.sw(7, DOWN, 27)
        self.slli(7, 6, 1)
        self.addi(7, 7, 1)
        self.csrrci(0, 0x300, MIE)
        self.sw(7, 0, 26)
        self.addi(26, 26, 4)
        self.lw(5, 12, 29)
        self.csrrw(0, 0x341, 5)
        self.lw(5, 16, 29)
        self.csrrw(0, 0x342, 5)
        for i in range(3):
            self.lw(5 + i, 4 * i, 29)
        self.addi(29, 29, 32)
        self.mret()

    def end(self):
        for _ in range(4):
            self.addi(0, 0, 0)
        self.mark(127)
        self.csrrwi(0, 0x7c1, 0)
        self.csrrwi(0, 0x7c0, 1)
        self.ebreak()


CASES = {}


def case(f):
    CASES[f.__name__] = f
    return f


@case
def order():
    """Four lines at once: level 0xcf before 0x8f; the two equal ones by the higher id; 0x4f last."""
    a = Case((17, 20, 23, 24), {17: 0x40, 20: 0x80, 23: 0x80, 24: 0xc0})
    a.line(UP, 17, 20, 23, 24)
    a.mark(100)
    a.csrrsi(0, 0x300, MIE)
    a.end()
    return a, [100, 48, 49, 46, 47, 40, 41, 34, 35, 127]


@case
def preempt():
    """The handler of 17 raises 23 with a higher level: nested. Then the same with an equal level: after it."""
    a = Case((17, 18, 23, 24), {17: 0x40, 23: 0x80, 18: 0x40, 24: 0x40}, hook={17: lambda a: a.line(UP, 23), 18: lambda a: a.line(UP, 24)})
    a.csrrsi(0, 0x300, MIE)
    a.line(UP, 17)
    a.addi(0, 0, 0)
    a.addi(0, 0, 0)
    a.mark(101)
    a.line(UP, 18)
    a.end()
    return a, [34, 46, 47, 35, 101, 36, 37, 48, 49, 127]


@case
def priority_is_not_level():
    """Two level bits: 0x80 and 0xb0 are the same level (0xbf) with different priority. No nesting, but the priority orders them."""
    a = Case((17, 18, 23), {17: 0x80, 18: 0x90, 23: 0xb0}, nlbits=2, hook={17: lambda a: a.line(UP, 18, 23)})
    a.csrrsi(0, 0x300, MIE)
    a.line(UP, 17)
    a.end()
    return a, [34, 35, 46, 47, 36, 37, 127]


@case
def threshold():
    """mintthresh at the level of 17 (0x4f) holds 17 back but not 23."""
    a = Case((17, 23), {17: 0x40, 23: 0x80})
    a.li(5, 0x4f)
    a.csrrw(0, 0x347, 5)
    a.csrrsi(0, 0x300, MIE)
    a.line(UP, 17, 23)
    a.addi(0, 0, 0)
    a.addi(0, 0, 0)
    a.mark(100)
    a.csrrwi(0, 0x347, 0)
    a.end()
    return a, [46, 47, 100, 34, 35, 127]


@case
def pulses():
    """A pulse while interrupts are off: remembered by the edge-triggered 17, forgotten by the level-triggered 23. 24 is active low."""
    a = Case((17, 23, 24), {17: 0x40, 23: 0x80, 24: 0x20}, edge=(17,), negative=(24,), enable=(17, 23))
    a.line(UP, 17, 23, 24)
    a.line(DOWN, 17, 23)
    a.csrrsi(0, 0x300, MIE)
    a.addi(0, 0, 0)
    a.mark(100)
    a.li(5, 1 << 24)
    a.csrrs(0, IE, 5)
    a.addi(0, 0, 0)
    a.mark(101)                                      # line 24 is high: not active
    a.csrrci(0, 0x300, MIE)
    a.line(DOWN, 24)
    a.csrrs(5, IP, 0)
    a.srli(5, 5, 24)
    a.addi(5, 5, 110)
    a.sw(5, 0, 26)
    a.addi(26, 26, 4)
    a.end()
    return a, [34, 35, 100, 101, 111, 127]


@case
def software():
    """Id 16 has no line: software sets its pending bit, hardware vectoring clears it."""
    a = Case((16,), {16: 0x40}, edge=(16,))
    a.csrrsi(0, 0x300, MIE)
    a.li(5, 1 << 16)
    a.csrrs(0, IP, 5)
    a.addi(0, 0, 0)
    a.addi(0, 0, 0)
    a.csrrs(5, IP, 0)
    a.srli(5, 5, 16)
    a.addi(5, 5, 110)
    a.sw(5, 0, 26)
    a.addi(26, 26, 4)
    a.end()
    return a, [32, 33, 110, 127]


@case
def chain():
    """mnxti in the main program at level 0 with interrupts off: 23, then 17, then nothing. No trap is taken."""
    a = Case((), {17: 0x40, 23: 0x80})
    a.line(UP, 17, 23)
    for drop in (23, 17, None):
        a.csrrsi(5, 0x345, 0x10)                     # one of the five bits is enough to take it; MIE stays off
        a.li(6, "table")
        a.beq(5, 0, f"no {drop}")
        a.sub(5, 5, 6)
        a.label(f"no {drop}")
        a.srli(5, 5, 2)
        a.sw(5, 0, 26)
        a.csrrs(5, 0xfb1, 0)
        a.srli(5, 5, 24)
        a.sw(5, 4, 26)
        a.addi(26, 26, 8)
        if drop:
            a.line(DOWN, drop)
            a.addi(0, 0, 0)
    a.end()
    return a, [23, 0x8f, 17, 0x4f, 0, 0x4f, 127]


@case
def user_mode():
    """U-mode is interrupted although MIE = 0 and mintthresh = 255; the handler returns to it. Then ecall: exception 8, minhv = 0."""
    a = Case((17,), {17: 0x10})
    a.addi(5, 0, -1)
    a.csrrw(0, 0x3bf, 5)
    a.li(5, 0x1f000000)
    a.csrrw(0, 0x3a3, 5)
    a.addi(5, 0, 255)
    a.csrrw(0, 0x347, 5)
    a.li(5, 0x1888)
    a.csrrc(0, 0x300, 5)
    a.li(5, "user")
    a.csrrw(0, 0x341, 5)
    a.line(UP, 17)
    a.mark(100)
    a.mret()
    a.label("user")
    a.mark(101)
    a.label("call")
    a.ecall()
    return a, [100, 34, 35, 101, 0, "call", 8]


@case
def table_fault():
    """The table lies outside the instruction memory: fetch fault with minhv = 1 and the address of the entry in mepc."""
    a = Case((17,), {17: 0x40}, table=0x8000)
    a.csrrsi(0, 0x300, MIE)
    a.line(UP, 17)
    a.end()
    return a, [1, 0x8000 + 4 * 17, 1]


@case
def wait():
    """wfi with MIE = 0 ends when the interrupt is pending and the interrupt is not taken before MIE is set."""
    a = Case((23,), {23: 0x80})
    a.line(UP, 23)
    a.wfi()
    a.mark(100)
    a.csrrsi(0, 0x300, MIE)
    a.end()
    return a, [100, 46, 47, 127]


@case
def scratch():
    """mscratchcsw: a move when the previous mode is M, a swap when it is U. mscratchcswl: a swap when just one of the levels is 0."""
    a = Case((), {17: 0x40})
    a.addi(5, 0, 55)
    a.csrrw(0, 0x340, 5)
    a.addi(5, 0, 66)
    for number, cause in ((0x348, 0x30000000), (0x348, 0), (0x349, 0x30000000), (0x349, 0x30010000)):
        a.li(6, cause)                               # previous mode and level; the own level is 0
        a.csrrw(0, 0x342, 6)
        a.csrrw(5, number, 5)
        a.sw(5, 0, 26)
        a.addi(26, 26, 4)
    a.end()
    return a, [66, 55, 55, 66, 127]


def main():
    sim, out = sys.argv[1], {}
    for name, make in CASES.items():
        a, want = make()
        want = [a.labels[v] if isinstance(v, str) else v for v in want]
        with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
            try:
                n, hart = lockstep.run(sim, d, a.words(), [], 1, 20000, 0, 0, 0, clic=4)
                log = [int.from_bytes(hart.ram[0x100 + 4 * i:0x104 + 4 * i], "little") for i in range(len(want) + 1)]
                out[name] = {"events": n, "log": log[:-1], "pass": log == want + [0]}
                if log != want + [0]:
                    out[name]["expected"] = want
            except lockstep.model.Mismatch as e:
                out[name] = {"error": str(e), "pass": False}
    print(json.dumps({"cases": out, "pass": all(v["pass"] for v in out.values())}, indent=1))


if __name__ == "__main__":
    main()
