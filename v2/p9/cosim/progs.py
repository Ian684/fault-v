"""Random programs for the lock-step check. Every program ends in EBREAK with the halt mode on.

Registers: x1-x15 random data; x16-x19 work of the trap handlers; x23 where to go on after a fetch fault; x24 = 1 asks the handler to
return in M-mode from an ecall; x25 loop counter; x26 data, x27 devices, x28 middle of the data; x29 stack of the handlers; x30, x31 work.
"""
from asm import Asm, OPS, OPI, LOADS, STORES, BRANCHES

RAM, DEV = 0x10000000, 0x40000000
CSRS = [0x300, 0x301, 0x304, 0x306, 0x340, 0x341, 0x342, 0x343, 0x344, 0xf11, 0xf12, 0xf13, 0xf14, 0xf15, 0xb00, 0xb80, 0xb02, 0xb82, 0xc00, 0xc01, 0xc02,
        0xc80, 0xc81, 0xc82, 0x320, 0x323, 0x33f, 0xb03, 0xb1f, 0xb83, 0xc03, 0xc9f, 0x3a0, 0x3a1, 0x3a3, 0x3a4, 0x3b0, 0x3b1, 0x3bf, 0x3c0, 0x100, 0x105, 0x180,
        0x302, 0x303, 0x310, 0x30a, 0x31a, 0x7a0, 0x7b0, 0x7c0, 0x7c1, 0x307, 0x345, 0x347, 0x348, 0x349, 0x350, 0x351, 0x352, 0x353, 0x354, 0x357, 0xfb1]
WRITABLE = [0x340, 0x343, 0x306, 0x342, 0x341, 0x344, 0x301, 0x320, 0xb00, 0xb80, 0xb02, 0xb82]   # any value is harmless


class Program:
    csrs, writable = CSRS, WRITABLE

    def __init__(self, rng, features=()):
        self.r, self.f, self.a, self.n = rng, set(features), Asm(), 0

    def new(self, name="l"):
        self.n += 1
        return f"{name}{self.n}"

    def reg(self):
        return self.r.randrange(16)

    def value(self):
        r = self.r
        return r.choice([0, 1, 0xffffffff, 0x80000000, 0x7fffffff, r.randrange(-64, 64), 1 << r.randrange(32), r.getrandbits(32), r.getrandbits(32)])

    # ---- blocks
    def alu(self):
        a, r = self.a, self.r
        for _ in range(r.randrange(1, 9)):
            k = r.randrange(10)
            if k < 4:
                getattr(a, r.choice(list(OPS)))(self.reg(), self.reg(), self.reg())
            elif k < 7:
                getattr(a, r.choice(list(OPI)))(self.reg(), self.reg(), r.randrange(-2048, 2048))
            elif k == 7:
                getattr(a, r.choice(["slli", "srli", "srai"]))(self.reg(), self.reg(), r.randrange(32))
            elif k == 8:
                a.custom(r.randrange(12), self.reg(), self.reg(), self.reg())
            else:
                r.choice([a.lui, a.auipc])(self.reg(), self.value())

    def constant(self):
        self.a.li(self.reg(), self.value())

    def memory(self):
        a, r = self.a, self.r
        for _ in range(r.randrange(1, 6)):
            name = r.choice([*LOADS, *STORES])
            size = 1 << {"b": 0, "h": 1, "w": 2}[name[1]]
            off = r.randrange(-2048, 2048)
            if r.random() < 0.93:
                off &= -size
            getattr(a, name)(self.reg(), off, r.choice([26, 28, 28, 28]) if off >= 0 else 28)

    def device(self):
        a, r = self.a, self.r
        k = r.random()
        if k < 0.5:
            getattr(a, r.choice(list(LOADS)))(self.reg(), r.randrange(0, 256), 27)
        elif k < 0.65:
            getattr(a, r.choice(["lw", "sw", "lb", "sh"]))(self.reg(), 0x100 + 4 * r.randrange(8), 27)       # bus error
        elif k < 0.8:
            a.li(30, r.choice([0x0ffffffc, 0x10004000, 0x50000000, 0, 0x02000000, 0x0c000004, 0xfffffffc, r.getrandbits(32)]))
            getattr(a, r.choice(["lw", "sw", "lbu", "sh"]))(self.reg(), r.randrange(0, 4), 30)                # nothing there
        else:
            a.li(30, 1 << r.choice(self.lines()))
            a.sw(30, r.choice([0x200, 0x204]), 27)                                                       # raise or drop a line

    def lines(self):
        return [3, 7, 11]

    def branch(self):
        a, r = self.a, self.r
        end = self.new()
        getattr(a, r.choice(list(BRANCHES)))(self.reg(), self.reg(), end)
        for _ in range(r.randrange(0, 4)):
            r.choice([self.alu, self.constant, self.memory])()
        a.label(end)

    def loop(self):
        a, r = self.a, self.r
        top = self.new()
        a.addi(25, 0, r.randrange(1, 7))
        a.label(top)
        for _ in range(r.randrange(1, 4)):
            r.choice([self.alu, self.memory, self.memory, self.device])()
        a.addi(25, 25, -1)
        a.bne(25, 0, top)

    def call(self):
        a, r = self.a, self.r
        f, end = self.new(), self.new()
        if r.random() < 0.5:
            a.jal(r.choice([1, 5, 0]), f)
        else:
            a.li(30, f)
            a.jalr(r.choice([1, 5, 30, 0]), 30, r.choice([0, 0, 1]))
        self.alu()
        a.label(f)
        self.alu()
        a.j(end)
        a.label(end)

    def wild_jump(self):
        """Misaligned target or one outside the instruction memory."""
        a, r = self.a, self.r
        end = self.new()
        a.li(23, end)
        if r.random() < 0.4:
            a.li(30, end)
            a.jalr(self.reg(), 30, 2)
        else:
            a.li(30, r.choice([0x4000, 0x4002, 0xfffffff0, 0x10000000, r.getrandbits(32) | 0x8000]))
            a.jalr(self.reg(), 30, 0)
        a.label(end)

    def csr(self):
        a, r = self.a, self.r
        for _ in range(r.randrange(1, 5)):
            n, op, rd = r.choice(self.csrs), r.choice(["csrrw", "csrrs", "csrrc", "csrrwi", "csrrsi", "csrrci"]), self.reg()
            if r.random() < 0.5 and n in self.writable:
                getattr(a, op)(rd, n, self.reg())
            elif n in (0xf11, 0xf12, 0xf13, 0xf14, 0xf15, 0xc00, 0xc01, 0xc02, 0xc80, 0xc82, 0xc03) and r.random() < 0.4:
                getattr(a, op)(rd, n, self.reg())                  # read only: illegal when it writes
            else:
                getattr(a, r.choice(["csrrs", "csrrc", "csrrsi", "csrrci"]))(rd, n, 0)

    def status(self):
        """Interrupt enables, previous mode, MPRV, TW."""
        a, r = self.a, self.r
        k = r.randrange(5)
        if k == 0:
            r.choice([a.csrrsi, a.csrrci])(self.reg(), 0x300, r.choice([8, 8, 8, 0, 31]))
        elif k == 1:
            a.li(30, r.getrandbits(32) & 0x221888 | r.choice([0, 8]))
            a.csrrw(self.reg(), 0x300, 30)
        elif k == 2:
            a.li(30, r.getrandbits(32) | r.choice([0, 0x888]))
            a.csrrw(self.reg(), 0x304, 30)
        elif k == 3:
            a.li(30, r.getrandbits(32) & 0xa0000)
            r.choice([a.csrrs, a.csrrc])(self.reg(), 0x300, 30)
        else:
            a.li(30, r.getrandbits(3))
            a.csrrw(self.reg(), 0x306, 30)

    def protect(self):
        """PMP entries 0-7, never locked."""
        a, r = self.a, self.r
        for _ in range(r.randrange(1, 4)):
            if r.random() < 0.5:
                a.li(30, r.choice([RAM >> 2, (RAM >> 2) + r.randrange(4096), r.randrange(0x1000), (RAM + 0x1fff) >> 2, 0x10000fff, (DEV >> 2) + 0x1ff, r.getrandbits(32)]))
                a.csrrw(self.reg(), 0x3b0 + r.randrange(8), 30)
            else:
                a.li(30, r.getrandbits(32) & 0x1f1f1f1f)
                a.csrrw(self.reg(), 0x3a0 + r.randrange(2), 30)

    def system(self):
        a, r = self.a, self.r
        k = r.randrange(9)
        if k < 3:
            a.addi(24, 0, r.randrange(2))
            a.ecall()
        elif k == 3:
            a.ebreak()
        elif k == 4:
            a.fence()
        elif k == 5:
            a.word(r.choice([0, 0xffffffff, 0x0000100f, 0x10200073, 0x7b200073, 0x12000073, 0x00200073, 0x30200173, 0x0000202f, 0x02007033 | 1 << 26, 0x0000700b | 1 << 25 | 1 << 26,
                             0x00003003, 0x0000b023, 0x40001013, 0x40002033, 0x00002063, 0x00001067, r.getrandbits(25) << 7 | 0x57]))
        elif k == 6:
            a.addi(30, 0, -1)
            a.csrrw(0, 0x304, 30)
            a.wfi()
        else:
            self.leave()

    def leave(self):
        """mret to the next block, in U- or M-mode"""
        a, r = self.a, self.r
        end = self.new()
        a.li(30, 0x1800)
        r.choice([a.csrrc, a.csrrc, a.csrrs])(0, 0x300, 30)
        a.li(30, end)
        a.csrrw(0, 0x341, 30)
        a.mret()
        a.label(end)

    def blocks(self):
        return [(self.alu, 8), (self.constant, 6), (self.memory, 8), (self.device, 4), (self.branch, 6), (self.loop, 3), (self.call, 3), (self.wild_jump, 1),
                (self.csr, 4), (self.status, 4), (self.protect, 1), (self.system, 4)]

    # ---- frame
    def handlers(self):
        """One direct handler: interrupt = drop the line; fetch fault = go on at x23; ecall with x24 = 1 = return in M-mode."""
        a = self.a
        a.label("trap")
        a.csrrs(16, 0x342, 0)
        a.bge(16, 0, "exception")
        a.addi(17, 0, 1)
        a.sll(17, 17, 16)
        a.sw(17, 0x204, 27)
        a.mret()
        self.exception()

    def exception(self):
        a = self.a
        a.label("exception")
        a.csrrs(17, 0x341, 0)
        a.addi(18, 0, 1)
        a.andi(16, 16, 31)
        a.bne(16, 18, "skip")
        a.lui(18, 0x4000)
        a.bltu(17, 18, "to M")                  # PMP denied the fetch: go on there in M-mode
        a.addi(17, 23, 0)
        a.j("resume")
        a.label("skip")
        a.addi(17, 17, 4)
        a.beq(24, 0, "resume")
        a.label("to M")
        a.li(18, 0x1800)
        a.csrrs(0, 0x300, 18)
        a.label("resume")
        a.csrrw(0, 0x341, 17)
        a.mret()

    def start(self):
        a, r = self.a, self.r
        a.li(26, RAM)
        a.li(27, DEV)
        a.li(28, RAM + 0x800)
        a.li(29, RAM + 0x4000)
        a.li(30, "trap")
        a.csrrw(0, 0x305, 30)
        a.csrrwi(0, 0x7c0, 0)
        for i in range(1, 16):
            a.li(i, self.value())
        if r.random() < 0.9:                     # U-mode may use everything until `protect`
            a.addi(30, 0, -1)
            a.csrrw(0, 0x3bf, 30)
            a.li(30, 0x1f000000)
            a.csrrw(0, 0x3a3, 30)

    def finish(self):
        a = self.a
        a.addi(24, 0, 1)
        a.ecall()
        a.csrrci(0, 0x300, 8)
        a.csrrwi(0, 0x7c0, 1)
        a.ebreak()

    def build(self, size):
        a, r = self.a, self.r
        a.j("start")
        self.handlers()
        a.label("start")
        self.start()
        names, weight = zip(*self.blocks())
        while a.here < size:
            after = self.new()
            a.li(23, after)                      # wherever this block gets lost, the program goes on behind it
            r.choices(names, weight)[0]()
            a.label(after)
        self.finish()
        return a.words(), [r.getrandbits(32) for _ in range(1024)]
