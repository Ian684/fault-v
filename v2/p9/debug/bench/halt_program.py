"""Program for the halt test: python3 -I halt_program.py <seed> <image file>. An endless loop over random blocks of every instruction kind.
Its sequence of instructions, values and stores does not depend on time, except x31 and stores to the timer. Registers: x1-x15 random data,
x16 data memory, x17 loop counter, x18-x19 work, x20-x22 trap handler, x24 = 1: ecall returns to M-mode, x31 time."""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "cosim"))
from asm import BRANCHES, LOADS, OPI, OPS, STORES, Asm, image  # noqa: E402

MSTATUS, MIE, MTVEC, MEPC, MCAUSE, MTVAL = 0x300, 0x304, 0x305, 0x341, 0x342, 0x343
MSIP, MTIMECMP = 0x02000000, 0x02004000


def program(seed, blocks=260):
    r, a = random.Random(seed), Asm()
    n = [0]

    def new():
        n[0] += 1
        return f"l{n[0]}"

    def x():
        return r.randrange(1, 16)

    def alu():
        if r.random() < 0.6:
            getattr(a, r.choice(list(OPS)))(x(), x(), x())
        elif r.random() < 0.7:
            getattr(a, r.choice(list(OPI)))(x(), x(), r.randrange(-2048, 2048))
        else:
            getattr(a, r.choice(["slli", "srli", "srai"]))(x(), x(), r.randrange(32))

    def memory():
        if r.random() < 0.5:
            getattr(a, r.choice(list(LOADS)))(x(), r.randrange(0, 1024), 16)      # some are misaligned: exception
        else:
            getattr(a, r.choice(list(STORES)))(x(), r.randrange(0, 1024), 16)
        if r.random() < 0.7:
            k = r.choice(["w", "h", "b"])
            step = dict(w=4, h=2, b=1)[k]
            getattr(a, "s" + k)(x(), r.randrange(0, 1024, step), 16)
            getattr(a, "l" + k)(x(), r.randrange(0, 1024, step), 16)

    def custom():
        a.custom(r.randrange(6), x(), x(), x())

    def branch():
        end = new()
        getattr(a, r.choice(list(BRANCHES)))(x(), x(), end)
        alu()
        a.label(end)

    def call():
        f, end = new(), new()
        if r.random() < 0.5:
            a.jal(x(), f)
        else:
            a.li(18, f)
            a.jalr(x(), 18, r.choice([0, 1]))
        a.j(end)
        a.label(f)
        alu()
        a.label(end)

    def exception():
        k = r.randrange(6)
        if k == 0:
            a.ebreak()
        elif k == 1:
            a.word(r.choice([0, 0xffffffff, 0x0000707f, 0x7b002073 | x() << 7, 0x7b102073 | x() << 7, 0x7b200073]))     # illegal; dcsr, dpc, dret outside debug mode
        elif k == 2:
            a.li(18, r.choice([0x50000000, 0x0ffffffc, 0x00000100]))
            getattr(a, r.choice(["lw", "sw"]))(x(), 0, 18)                                         # nothing there
        elif k == 3:
            a.li(24, 0)
            a.ecall()
        else:
            a.csrrw(x(), r.choice([0x340, MTVAL, MCAUSE, MEPC]), x())
            a.csrrs(x(), r.choice([0x340, 0x301, MSTATUS, MIE, MEPC, MCAUSE, MTVAL]), 0)

    def user():
        go = new()
        a.li(18, go)
        a.csrrw(0, MEPC, 18)
        a.li(18, 0x1800)
        a.csrrc(0, MSTATUS, 18)
        a.mret()
        a.label(go)
        for _ in range(r.randrange(1, 5)):
            r.choice([alu, memory, branch, custom, lambda: a.csrrs(x(), MSTATUS, 0), a.ebreak])()
        a.li(24, 1)
        a.ecall()

    def software_interrupt():
        a.li(18, MSIP)
        a.addi(19, 0, 1)
        if r.random() < 0.5:
            a.sw(19, 0, 18)
        else:                               # pending first, taken when enabled
            a.csrrci(0, MSTATUS, 8)
            a.sw(19, 0, 18)
            alu()
            a.csrrsi(0, MSTATUS, 8)
        alu()

    def sleep():
        a.csrrci(0, MSTATUS, 8)
        a.li(18, MTIMECMP)
        a.csrrs(31, 0xc01, 0)
        a.addi(31, 31, r.randrange(10, 120))
        a.sw(0, 4, 18)
        a.sw(31, 0, 18)
        a.li(19, 0x80)
        a.csrrs(0, MIE, 19)
        a.wfi()
        a.csrrc(0, MIE, 19)
        a.csrrsi(0, MSTATUS, 8)

    a.j("start")
    a.org(0x40)
    a.label("trap")
    a.csrrs(20, MCAUSE, 0)
    a.csrrs(21, MEPC, 0)
    a.blt(20, 0, "irq")
    a.addi(21, 21, 4)
    a.csrrw(0, MEPC, 21)
    a.addi(20, 20, -8)
    a.bne(20, 0, "back")                    # not an ecall from U-mode
    a.beq(24, 0, "back")
    a.li(22, 0x1800)
    a.csrrs(0, MSTATUS, 22)
    a.addi(24, 0, 0)
    a.label("back")
    a.mret()
    a.label("irq")
    a.li(22, MSIP)
    a.sw(0, 0, 22)
    a.mret()
    a.label("start")
    a.li(18, "trap")
    a.csrrw(0, MTVEC, 18)
    a.csrrw(0, 0x7c0, 0)                    # halt mode off
    a.li(18, 0xffffffff)
    a.csrrw(0, 0x3b0, 18)
    a.li(18, 0x1f)
    a.csrrw(0, 0x3a0, 18)                   # U-mode may use everything
    for i in range(1, 16):
        a.li(i, r.getrandbits(32))
    for i in range(17, 32):
        a.addi(i, 0, 0)
    a.li(16, 0x10000000)
    a.csrrsi(0, MIE, 8)
    a.csrrsi(0, MSTATUS, 8)
    a.label("top")
    a.addi(17, 17, 1)
    a.xor(1 + seed % 15, 1 + seed % 15, 17)
    kinds = [alu] * 5 + [memory] * 5 + [custom] * 2 + [branch] * 2 + [call, exception, exception, user, software_interrupt, sleep, a.fence]
    for _ in range(blocks):
        r.choice(kinds)()
    a.j("top")
    return a


if __name__ == "__main__":
    a = program(int(sys.argv[1]))
    r = random.Random(sys.argv[1])
    words = a.words()
    assert len(words) <= 4000, len(words)
    image(sys.argv[2], words, [r.getrandbits(32) for _ in range(512)])
