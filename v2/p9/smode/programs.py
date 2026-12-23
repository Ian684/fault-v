"""Random programs for the S-mode variant: the blocks of cosim/progs.py plus page tables, delegation and the supervisor CSRs.

Addresses. The instruction memory (16 KB) is mapped at n * 4 MB: 0 through a table of 4 KB pages, 1 for U-mode, 2 for S-mode, 3 for the
S-mode trap handler. M-mode uses physical addresses, so its handler continues at the low 14 bits of a virtual address. Data memory (32 KB):
page 0 data, 1 more data, 2 and 3 root tables, 4 table of the code, 5 table of the data, 6 table for 16 more pages, 7 random words.
The root entries of the S handler and of the devices are never changed, and no page is writable that holds a table, since this would need
an sfence.vma after each store. A program is "tame" (every cause may be delegated) or "wild" (random satp, PMP and stvec; faults that could
hit the S handler itself then always go to M-mode). One cause per program is never delegated: the S handler uses it to get to M-mode.

More registers: x19-x22 work of the S handler.
"""
from progs import CSRS, DEV, RAM, WRITABLE, Program

PAGE = 0x1000
ROOTS, CODE, DATA, MORE, JUNK = (2, 3), 4, 5, 6, 7
HANDLER = 0xc00000
V, R, W, X, U, G, A, D = (1 << i for i in range(8))
GATES = {9: 0x73, 3: 0x100073, 2: 0}
FAULTS = 1 << 1 | 1 << 5 | 1 << 7 | 1 << 12 | 1 << 13 | 1 << 15


def ppn(page):
    return (RAM >> 12) + page


class SProgram(Program):
    csrs = CSRS + [0x100, 0x104, 0x105, 0x106, 0x10a, 0x140, 0x141, 0x142, 0x143, 0x144, 0x180, 0x302, 0x303, 0x312] * 2
    writable = WRITABLE + [0x140, 0x141, 0x142, 0x143, 0x106, 0x10a, 0x30a, 0x144, 0x312]

    def __init__(self, rng, features=()):
        super().__init__(rng, features)
        self.wild, self.bare = rng.random() < 0.5, True
        self.gate = rng.choice(list(GATES))

    # ---- page tables
    def leaf(self, page, flags, level=0):
        """A PTE that mostly works; page is a physical page number."""
        r = self.r
        if r.random() < 0.25:
            flags ^= r.choice([V, R, X, U, U, A, D, D, G, R | X, 1 << 8, 1 << 9])
        if r.random() < 0.04:
            page |= r.choice([1, 1 << 9, 1 << 20, 1 << 21])                  # misaligned megapage, more than 32 address bits
        safe = page not in range(ppn(2), ppn(8)) and not (level and page >> 10 == RAM >> 22)
        return page << 10 | (flags if safe else flags & ~W)

    def pointer(self, page):
        r = self.r
        return page << 10 | (V if r.random() < 0.93 else r.choice([0, V | D, V | A, V | U, V | G, V | 1 << 8, V | W]))

    def entry(self, table, i):
        """A random value for one entry."""
        r = self.r
        user, rw = r.choice([0, U]), r.choice([R, R | W, R | W, R | W | X, X, R | X, W])
        if table in ROOTS:
            if i in (0, 1, 2):
                if r.random() < (0.6 if i == 0 else 0.15):
                    return self.pointer(ppn(CODE))
                return self.leaf(0, V | R | X | A | D | {0: user, 1: U, 2: 0}[i], 1)
            if i in (64, 65):
                if r.random() < 0.85:
                    return self.pointer(ppn(r.choice([{64: DATA, 65: MORE}[i]] * 5 + [DATA, MORE, table] + [JUNK, JUNK, 0x4000, (DEV - RAM) >> 12, (1 << 20)] * self.wild)))
                return self.leaf(RAM >> 12, V | rw | A | D | user, 1)
            return self.leaf(r.choice([DEV >> 12, 0, RAM >> 12]), V | rw | A | D | user, 1)
        if table == CODE:
            return self.leaf(i if i < 4 else r.randrange(5), V | R | X | A | D | user | r.choice([0, W]))
        return self.leaf(ppn(0) if table == DATA and i == 0 and r.random() < 0.8 else r.choice([ppn(0), ppn(0), ppn(1), ppn(1), ppn(r.randrange(8)), DEV >> 12, 0, 0x20000]),
                         V | rw | A | D | user)

    ENTRIES = {2: (0, 1, 2, 64, 65, 66, 257), 3: (0, 1, 2, 64, 65, 66, 257), CODE: range(5), DATA: range(4), MORE: range(16)}

    def data(self):
        r = self.r
        pages = [[r.getrandbits(32) for _ in range(1024)] if p in (0, 1, JUNK) else [0] * 1024 for p in range(8)]
        for t, entries in self.ENTRIES.items():
            for i in entries:
                pages[t][i] = self.entry(t, i)
        for t in ROOTS:
            pages[t][3] = V | R | X | A
            pages[t][DEV >> 22] = (DEV >> 12) << 10 | V | R | W | A | D
        return [w for p in pages for w in p]

    def to_m(self):
        self.a.addi(24, 0, 1)
        self.a.ecall()
        self.a.addi(24, 0, 0)

    def tables(self):
        """Changes some entries in M-mode, then sfence.vma."""
        a, r = self.a, self.r
        self.to_m()
        a.li(30, 0x20000)
        a.csrrc(0, 0x300, 30)
        for _ in range(r.randrange(1, 5)):
            t = r.choice(list(self.ENTRIES))
            i = r.choice(self.ENTRIES[t])
            a.li(31, RAM + PAGE * t + 4 * i)
            a.li(30, self.entry(t, i))
            a.sw(30, 0, 31)
        a.sfence()
        self.leave(False)

    def fence(self):
        a, r = self.a, self.r
        a.sfence(r.choice([0, 0, self.reg()]), r.choice([0, 0, self.reg()]))

    def satp(self):
        a, r = self.a, self.r
        root = r.choice([ppn(r.choice(ROOTS))] * 6 + [ppn(JUNK), ppn(CODE), 0, DEV >> 12, ppn(ROOTS[0]) | 1 << 20, r.getrandbits(22)] * self.wild)
        on, bare = r.random() < 0.85, self.bare
        if bare or not on:                                                   # the S handler moves: nothing may be delegated in between
            self.to_m()
        a.li(30, on << 31 | r.choice([0, 0, r.getrandbits(9)]) << 22 | root)
        a.csrrw(self.reg(), 0x180, 30)
        self.bare = not on
        if bare or not on:
            self.handler_address()
            self.leave(False)
        if r.random() < 0.5:
            self.fence()

    def pages(self):
        """Loads and stores in several pages, mapped or not."""
        a, r = self.a, self.r
        for _ in range(r.randrange(2, 10)):
            a.li(30, r.choice([RAM + 0x400000 + PAGE * r.randrange(17)] * 8 + [RAM + PAGE * r.randrange(8), 0x10800000, 0x40400000, 0x400000, 0xc00000, DEV]) + 4 * r.randrange(1024))
            if r.random() < 0.6:
                getattr(a, r.choice(["lw", "lw", "lb", "lhu"]))(self.reg(), r.choice([0, 0, 0, 1, 2]), 30)
            else:
                getattr(a, r.choice(["sw", "sw", "sb", "sh"]))(self.reg(), r.choice([0, 0, 0, 1, 2]), 30)

    # ---- privilege
    def alias(self, mode):
        return self.r.choice({0: [0x400000] * 4 + [0], 1: [0x800000] * 4 + [0], 3: [0]}[mode])

    def leave(self, climb=True):
        """To U-, S- or M-mode through mret, or through sret"""
        a, r = self.a, self.r
        end, mode = self.new(), r.choice([0, 0, 0, 1, 1, 1, 1, 3])
        if climb and r.random() < 0.6:
            self.to_m()
        if r.random() < 0.65 or mode == 3:
            a.li(30, 0x1800)
            a.csrrc(0, 0x300, 30)
            a.li(30, mode << 11)
            a.csrrs(0, 0x300, 30)
            a.li(30, end)
            self.offset(self.alias(mode))
            a.csrrw(0, 0x341, 30)
            a.mret()
        else:
            a.li(30, 0x100)
            getattr(a, "csrrs" if mode else "csrrc")(self.reg(), 0x100, 30)
            a.li(30, end)
            self.offset(self.alias(mode))
            a.csrrw(0, 0x141, 30)
            a.sret()
        a.label(end)

    def offset(self, v):
        self.a.lui(31, v)
        self.a.add(30, 30, 31)

    def delegate(self):
        a, r = self.a, self.r
        up = r.random() < 0.5
        if up:
            self.to_m()
        a.li(30, r.getrandbits(32) & ~(1 << self.gate) & ~(FAULTS if self.wild else 0) | r.choice([0, 0x300]) & ~(1 << self.gate))
        a.csrrw(self.reg(), 0x302, 30)
        a.li(30, r.getrandbits(32) | r.choice([0, 0x222]))
        a.csrrw(self.reg(), 0x303, 30)
        if r.random() < 0.6:
            a.li(30, r.getrandbits(32) & 0x222)                              # software interrupts for S-mode
            a.csrrs(self.reg(), 0x344, 30)
            a.li(30, 0x222)
            a.csrrs(0, 0x304, 30)
        if up:
            self.leave(False)

    def status(self):
        a, r = self.a, self.r
        k = r.randrange(8)
        if k == 0:
            a.li(30, r.getrandbits(32) & (0x7e19aa if r.random() < 0.6 else 0x0c19aa) | r.choice([0, 8]))
            a.csrrw(self.reg(), 0x300, 30)
        elif k < 3:
            a.li(30, r.getrandbits(32) & 0xc0122 | r.choice([0, 2]))
            getattr(a, r.choice(["csrrw", "csrrs", "csrrc"]))(self.reg(), 0x100, 30)
        elif k == 3:
            a.li(30, r.getrandbits(32) | r.choice([0, 0x222]))
            getattr(a, r.choice(["csrrw", "csrrs", "csrrc"]))(self.reg(), 0x104, 30)
        elif k == 4:
            getattr(a, r.choice(["csrrsi", "csrrsi", "csrrci", "csrrwi"]))(self.reg(), r.choice([0x144, 0x344]), r.choice([2, 2, 2, 0, 31]))
        else:
            super().status()

    def vector(self):
        """stvec outside the code for a while"""
        a, r = self.a, self.r
        a.li(30, r.choice([HANDLER + 0x4000, 0xfffffffc, r.getrandbits(32) | 0x1000000]))
        a.csrrw(self.reg(), 0x105, 30)
        for _ in range(r.randrange(1, 3)):
            r.choice([self.alu, self.memory, self.csr, self.a.ecall])()
        self.handler_address()

    def on(self):
        self.a.csrrwi(0, 0x7c1, 2)
        self.bare = True
        self.handler_address()
        self.delegate()
        self.satp()

    def off(self):
        """S-mode switched off for a few blocks"""
        a, r = self.a, self.r
        self.to_m()
        a.csrrwi(self.reg(), 0x7c1, r.choice([0, 0, 0, 1, 2]))
        for _ in range(r.randrange(3)):
            r.choice([self.alu, self.memory, self.csr, self.status, self.fence, super().leave])()
        self.to_m()
        self.on()

    def handler_address(self):
        self.a.li(30, "strap")
        self.offset(0 if self.bare else HANDLER)
        self.a.csrrw(0, 0x105, 30)

    def system(self):
        a, r = self.a, self.r
        k = r.random()
        if k < 0.1:
            self.fence()
        else:
            end = self.new()
            a.li(30, end)                                                    # in case the block has an sret
            a.csrrw(0, 0x141, 30)
            super().system()
            a.label(end)
            a.addi(24, 0, 0)

    def protect(self):
        if self.wild:
            super().protect()

    def blocks(self):
        return super().blocks() + [(self.tables, 3), (self.satp, 2), (self.pages, 12), (self.leave, 9), (self.delegate, 3), (self.status, 4), (self.off, 1)] + [(self.vector, 1)] * self.wild

    # ---- handlers
    def handlers(self):
        a = self.a
        a.label("trap")
        a.csrrs(16, 0x342, 0)
        a.bge(16, 0, "exception")
        a.addi(17, 0, 1)
        a.sll(17, 17, 16)
        a.sw(17, 0x204, 27)
        a.csrrc(0, 0x344, 17)
        a.mret()
        a.label("exception")
        a.csrrs(17, 0x341, 0)
        a.andi(16, 16, 31)
        a.srli(18, 17, 22)
        a.xori(18, 18, 3)
        a.beq(18, 0, "from S handler")
        self.retry(17, 16, 18, "fetch", "lost", "to M")
        a.addi(17, 17, 4)
        a.beq(24, 0, "resume")
        a.label("to M")
        a.li(18, 0x1800)
        a.csrrs(0, 0x300, 18)
        a.slli(17, 17, 18)
        a.srli(17, 17, 18)
        a.label("resume")
        a.csrrw(0, 0x341, 17)
        a.mret()
        a.label("from S handler")                                            # the gate, else a fault that ends the handler
        a.addi(17, 17, 4)
        a.addi(18, 0, self.gate)
        a.beq(16, 18, "to M")
        a.label("lost")
        a.addi(17, 23, 0)
        a.csrrs(18, 0x7c1, 0)
        a.beq(18, 0, "to M")
        a.csrrs(18, 0x180, 0)
        a.li(16, HANDLER)
        a.blt(18, 0, "mapped")
        a.addi(16, 0, 0)
        a.label("mapped")
        a.li(18, "strap")
        a.add(18, 18, 16)
        a.csrrw(0, 0x105, 18)
        a.j("to M")
        # S-mode, at HANDLER + address
        a.label("strap")
        a.csrrs(20, 0x142, 0)
        a.bge(20, 0, "s exception")
        a.addi(21, 0, 1)
        a.sll(21, 21, 20)
        a.sw(21, 0x204, 27)
        a.csrrc(0, 0x144, 21)
        a.andi(20, 20, 31)
        a.addi(20, 20, -1)
        a.beq(20, 0, "s return")
        a.csrrc(0, 0x104, 21)
        a.label("s return")
        a.sret()
        a.label("s exception")
        a.csrrs(19, 0x141, 0)
        a.andi(20, 20, 31)
        a.srli(22, 19, 22)
        a.xori(22, 22, 3)
        a.beq(22, 0, "s lost")                                               # the sret above with TSR = 1
        self.retry(19, 20, 22, "s fetch", "s lost", "gate")
        a.addi(19, 19, 4)
        a.bne(24, 0, "gate")
        a.csrrw(0, 0x141, 19)
        a.sret()
        a.label("s lost")
        a.addi(19, 23, 0)
        a.label("gate")                                                      # goes on in M-mode, then to the low 14 bits of x19
        a.addi(22, 24, 0)
        a.addi(24, 0, 1)
        a.word(GATES[self.gate])
        a.addi(24, 22, 0)
        a.slli(19, 19, 18)
        a.srli(19, 19, 18)
        a.jalr(0, 19, 0)

    def retry(self, pc, cause, t, name, lost, there):
        """Fetch faults: the same instruction again in M-mode when the address lies in one of the maps of the code, else on at x23."""
        a, end = self.a, self.new()
        a.addi(t, cause, -1)
        a.beq(t, 0, name)
        a.addi(t, cause, -12)
        a.bne(t, 0, end)
        a.label(name)
        a.slli(t, pc, 10)
        a.srli(t, t, 24)
        a.bne(t, 0, lost)
        a.srli(t, pc, 24)
        a.bne(t, 0, lost)
        a.j(there)
        a.label(end)

    def start(self):
        super().start()
        a = self.a
        if not self.wild:
            a.addi(30, 0, -1)
            a.csrrw(0, 0x3bf, 30)
            a.li(30, 0x1f000000)
            a.csrrw(0, 0x3a3, 30)
        self.on()

    def build(self, size):
        code, _ = super().build(size)
        return code, self.data()


VARIANTS = {name: (SProgram, {"smode": True, "dmem_bytes": 0x8000}, 0x00000a88) for name in ("smode", "smode:tlb2", "smode:tlb16")}
