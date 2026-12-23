"""Random programs for the CLIC variant: the blocks of cosim/progs.py plus the CLIC CSRs, nested handlers, tables and mnxti.

More registers: x20 number of interrupts, x21 mask of the lines with negative polarity, x22 address of the good vector table.
"""
from progs import DEV, RAM, Program, WRITABLE

IDS = [3, 7, 11, 16, 17, 18, 19, 20, 21, 22, 23, 24]
STACK = RAM + 0x4000


class ClicProgram(Program):
    writable = [n for n in WRITABLE if n not in (0x341, 0x342)]     # mcause also holds MPP, the previous level and minhv here

    def lines(self):
        return IDS

    def mask(self):
        r = self.r
        return r.choice([sum(1 << i for i in IDS), r.getrandbits(32), r.getrandbits(32), 1 << r.choice(IDS)])

    def configure(self):
        """One access to the CLIC registers."""
        a, r = self.a, self.r
        k = r.randrange(12)
        a.li(30, 0x1000 + r.randrange(8) if k < 6 else 0x1400 if k < 9 else 0x14a0 if k == 9 else r.choice([0x1001, 0x1008, 0x13ff, 0x1401, 0x147f, 0x1480, 0x149f, 0x14a1, 0, 0xfff, r.getrandbits(32)]))
        a.csrrw(self.reg(), 0x350, 30)
        if k < 3:
            a.li(30, r.getrandbits(32))                                      # clicintctl
            a.csrrw(self.reg(), 0x351, 30)
        elif k < 6:
            a.li(30, r.getrandbits(32) & (0xfbfbfbfb if r.random() < 0.7 else 0xffffffff))    # clicintattr
            a.csrrw(self.reg(), 0x352, 30)
        elif k == 6:
            a.li(30, self.mask())
            getattr(a, r.choice(["csrrw", "csrrs", "csrrc"]))(self.reg(), 0x351, 30)          # clicintip
        elif k < 9:
            a.li(30, self.mask())
            getattr(a, r.choice(["csrrw", "csrrs", "csrrs"]))(self.reg(), 0x352, 30)          # clicintie
        elif k == 9:
            a.csrrwi(self.reg(), 0x351, r.randrange(10))                     # mcliccfg.mnlbits
        else:
            getattr(a, r.choice(["csrrs", "csrrw"]))(self.reg(), r.choice([0x351, 0x352, 0x353, 0x355, 0x357]), 0)

    def levels(self):
        a, r = self.a, self.r
        k = r.randrange(7)
        if k == 0:
            a.li(30, r.choice([0, 0, r.getrandbits(8), r.getrandbits(32)]))
            a.csrrw(self.reg(), 0x347, 30)
        elif k == 1:                                                         # set the own level through mret
            end = self.new()
            a.li(30, r.choice([0, 0, r.getrandbits(8)]) << 16 | 0x38000000 | r.randrange(2) << 31 | r.randrange(32))
            a.csrrw(self.reg(), 0x342, 30)
            a.li(30, end)
            a.csrrw(0, 0x341, 30)
            a.mret()
            a.label(end)
        elif k == 2:                                                         # mret through a table entry
            entry, end = self.new(), self.new()
            a.li(30, r.choice([0x78000000, 0x48000000]))
            a.csrrw(self.reg(), 0x342, 30)
            a.li(30, entry)
            a.csrrw(0, 0x341, 30)
            a.mret()
            a.label(entry)
            a.address(end, r.choice([0, 0, 1, 2]))                           # bit 0 is ignored, bit 1 is misaligned
            a.label(end)
        elif k == 3:
            getattr(a, r.choice(["csrrsi", "csrrsi", "csrrci"]))(self.reg(), 0x345, r.choice([0, 8, 8, 2, 31, r.randrange(32)]))
        elif k == 4:
            a.li(30, r.getrandbits(8) << 16 | r.choice([0, 8]))
            getattr(a, r.choice(["csrrs", "csrrs", "csrrc", "csrrw"]))(self.reg(), 0x345, r.choice([30, 30, 0]))
        elif k == 5:
            getattr(a, r.choice(["csrrw", "csrrw", "csrrw", "csrrs", "csrrwi"]))(self.reg(), r.choice([0x348, 0x349]), self.reg())
        else:
            getattr(a, r.choice(["csrrs", "csrrs", "csrrw"]))(self.reg(), 0xfb1, r.choice([0, 0, 5]))

    def mode(self):
        """Leaves CLIC mode for a while, or points the table outside the memory."""
        a, r = self.a, self.r
        k, end = r.randrange(4), self.new()
        if k == 0:
            a.li(30, "trap")
            a.csrrw(self.reg(), 0x305, 30)                                   # CLINT mode
        elif k == 1:
            a.li(30, "trap")
            a.csrrci(self.reg(), 0x300, 8)
            a.csrrwi(self.reg(), 0x7c1, r.choice([0, 0, 1]))                 # also ends CLIC mode
            a.csrrw(self.reg(), 0x305, 30)
        elif k == 2:
            a.li(23, end)
            a.li(30, r.choice([0x4000, 0x8000, r.getrandbits(32) | 0x4000]))
            a.csrrw(self.reg(), 0x307, 30)
        for _ in range(r.randrange(3)):
            r.choice([self.alu, self.memory, self.device, self.csr])()
        a.label(end)
        self.enter()

    def enter(self):
        a = self.a
        a.csrrwi(0, 0x7c1, 1)
        a.csrrw(0, 0x307, 22)
        a.li(30, "base")
        a.csrrwi(0, 0x305, 3) if self.r.random() < 0.05 else None            # base 0 for one instruction
        a.ori(30, 30, 3)
        a.csrrw(0, 0x305, 30)

    def system(self):
        a, r = self.a, self.r
        if r.random() < 0.15:
            a.csrrwi(0, 0x347, 0)
            a.li(30, 0x1400)
            a.csrrw(0, 0x350, 30)
            a.li(30, self.mask())
            a.csrrw(0, 0x352, 30)
            a.wfi()
        else:
            super().system()

    def blocks(self):
        return super().blocks() + [(self.configure, 14), (self.levels, 10), (self.mode, 1)]

    # ---- handlers
    def handlers(self):
        super().handlers()                                                   # for CLINT mode
        a, r = self.a, self.r
        a.align(64)
        a.label("base")
        self.save()
        a.blt(16, 0, "plain")
        self.exception_nested()
        a.label("plain")
        self.serve()
        k = r.randrange(3)
        if k:                                                                # tail chaining
            again, done = self.new(), self.new()
            a.label(again)
            a.csrrsi(16, 0x345, 8)
            a.beq(16, 0, done)
            a.sub(16, 16, 22)
            a.srli(16, 16, 2)
            self.serve()
            if k == 2:
                self.body()
            a.j(again)
            a.label(done)
        self.restore()
        for i in range(3):
            a.label(f"vector{i}")
            self.save()
            self.serve()
            self.body()
            self.restore()
        a.align(128)
        a.label("table")
        for i in range(32):
            a.address(f"vector{r.randrange(3)}", r.randrange(2))

    def save(self):
        """x16 = mcause afterwards"""
        a = self.a
        if self.r.random() < 0.5:
            a.csrrw(16, self.r.choice([0x348, 0x349]), 16)
        a.addi(29, 29, -32)
        for i in range(4):
            a.sw(16 + i, 4 * i, 29)
        a.lui(17, 0x20000)
        a.csrrc(16, 0x300, 17)                                               # MPRV off: after a nested mret MPP is U
        a.and_(16, 16, 17)
        a.sw(16, 28, 29)
        for i, n in enumerate((0x350, 0x341, 0x342)):
            a.csrrs(16, n, 0)
            a.sw(16, 16 + 4 * i, 29)

    def restore(self):
        a = self.a
        a.csrrci(0, 0x300, 8)
        for i, n in enumerate((0x350, 0x341, 0x342)):
            a.lw(16, 16 + 4 * i, 29)
            a.csrrw(0, n, 16)
        a.lw(16, 28, 29)
        a.csrrs(0, 0x300, 16)
        for i in range(4):
            a.lw(16 + i, 4 * i, 29)
        a.addi(29, 29, 32)
        a.mret()

    def serve(self):
        """Interrupt x16 & 31: make its line inactive, clear the pending bit; every 8th time disable it."""
        a, end = self.a, self.new()
        a.addi(17, 0, 1)
        a.sll(17, 17, 16)
        a.and_(18, 17, 21)
        a.sltiu(18, 18, 1)
        a.slli(18, 18, 2)
        a.add(18, 18, 27)
        a.sw(17, 0x200, 18)                                                  # + 4 when the polarity is positive: drop the line
        a.li(18, 0x1400)
        a.csrrw(0, 0x350, 18)
        a.csrrc(0, 0x351, 17)
        a.addi(20, 20, 1)
        a.andi(18, 20, 7)
        a.bne(18, 0, end)
        a.csrrc(0, 0x352, 17)
        a.label(end)

    def body(self):
        a, r = self.a, self.r
        if r.random() < 0.8:
            a.csrrsi(0, 0x300, 8)                                            # higher levels may come in
        for _ in range(r.randrange(1, 4)):
            r.choice([self.alu, self.alu, self.memory, self.csr, a.ecall])()

    def exception_nested(self):
        a = self.a
        a.slli(17, 16, 1)
        a.blt(17, 0, "lost")                                                 # minhv: the table entry could not be read
        a.lw(17, 20, 29)
        a.andi(18, 16, 31)
        a.addi(18, 18, -1)
        a.bne(18, 0, "next")
        a.lui(18, 0x4000)
        a.bltu(17, 18, "in M")
        a.addi(17, 23, 0)
        a.j("epc")
        a.label("next")
        a.addi(17, 17, 4)
        a.beq(24, 0, "epc")
        a.label("in M")
        a.li(18, 0x30000000)
        a.or_(16, 16, 18)
        a.sw(16, 24, 29)
        a.label("epc")
        a.sw(17, 20, 29)
        self.restore()
        a.label("lost")                                                      # the interrupted program is not known any more: x23, level 0
        a.csrrw(0, 0x307, 22)
        a.li(29, STACK)
        a.csrrw(0, 0x341, 23)
        a.li(16, 0x38000000)
        a.csrrw(0, 0x342, 16)
        a.mret()

    def start(self):
        a, r = self.a, self.r
        a.li(22, "table")
        a.addi(20, 0, 0)
        a.li(23, "go")
        negative = r.choice([0, 0, r.getrandbits(32)])
        a.li(21, negative)
        super().start()
        self.enter()
        if r.random() < 0.8:
            for i in range(8):                                               # a full set-up; `configure` changes it later
                a.li(30, 0x1000 + i)
                a.csrrw(0, 0x350, 30)
                a.li(30, r.getrandbits(32))
                a.csrrw(0, 0x351, 30)
                a.li(30, r.getrandbits(32) & 0x03030303 | sum(4 << 8 * j for j in range(4) if negative >> 4 * i + j & 1))
                a.csrrw(0, 0x352, 30)
            a.li(30, 0x14a0)
            a.csrrw(0, 0x350, 30)
            a.csrrwi(0, 0x351, r.randrange(9))
            a.li(30, 0x1400)
            a.csrrw(0, 0x350, 30)
            a.li(30, self.mask())
            a.csrrw(0, 0x352, 30)
        a.label("go")

    def finish(self):
        a = self.a
        a.csrrwi(0, 0x7c1, 0)
        a.li(30, "trap")
        a.csrrw(0, 0x305, 30)
        super().finish()


VARIANTS = {name: (ClicProgram, {"clic": bits}, 0x01fe0888) for name, bits in (("clic", 4), ("clic:bits2", 2), ("clic:bits8", 8))}
