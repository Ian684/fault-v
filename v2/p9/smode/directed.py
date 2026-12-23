"""Directed S-mode and Sv32 cases with results written by hand: python3 -I directed.py <S-mode simulator folder>   (WSL)

Every trap handler logs mode << 28 | cause (bit 7: interrupt), the trap value and x10, then goes on behind the instruction (x23 after a fetch
fault). An ecall is thus a print of x10. The expected log below follows from the privileged specification, not from the model; the model
checks the same run step by step.
"""
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "cosim")]
import lockstep  # noqa: E402
from asm import Asm  # noqa: E402

RAM, DEV, LOG = 0x10000000, 0x40000000, 0x10000400
V, R, W, X, U, G, A, D = (1 << i for i in range(8))
RW, RX, AD = V | R | W | A | D, V | R | X | A, A | D
M, S = 3 << 28, 1 << 28
UCODE, VA = 0x400000, 0x20000000                 # the code for U-mode; 1024 pages of 4 KB for the case
ROOT, ROOT2, TABLE, TABLE2, P5, P6 = 2, 3, 4, 1, 5, 6            # pages of the data memory
FETCH, LOAD, STORE, IRQ = 12, 13, 15, 0x80


def at(page, offset=0):
    return RAM + 0x1000 * page + offset


def pte(address, flags):
    return address >> 12 << 10 | flags


class Case(Asm):
    def __init__(self, medeleg=0, mideleg=0):
        super().__init__()
        self.pages = [[0] * 1024 for _ in range(8)]
        for root, table in ((ROOT, TABLE), (ROOT2, TABLE2)):
            self.pages[root][0] = pte(0, RX)                          # code for S-mode
            self.pages[root][1] = pte(0, RX | U)                      # code for U-mode
            self.pages[root][RAM >> 22] = pte(RAM, RW)
            self.pages[root][DEV >> 22] = pte(DEV, RW)
            self.pages[root][VA >> 22] = pte(at(table), V)
        self.j("start")
        self.trap("m", 16, 17, 0x342, 0x343, 0x341, M, self.mret)
        self.trap("s", 19, 20, 0x142, 0x143, 0x141, S, self.sret)
        self.label("start")
        self.li(26, LOG)
        self.li(27, DEV)
        for csr, value in ((0x305, "m"), (0x3bf, 0xffffffff), (0x3a3, 0x1f000000), (0x7c0, 0), (0x7c1, 2), (0x105, "s"), (0x302, medeleg), (0x303, mideleg), (0x180, 1 << 31 | at(ROOT) >> 12)):
            self.li(5, value)
            self.csrrw(0, csr, 5)
        self.sfence()
        self.addi(24, 0, 0)

    def trap(self, name, t, u, cause, tval, epc, tag, back):
        self.align(4)
        self.label(name)
        self.csrrs(t, cause, 0)
        self.srli(u, t, 24)
        self.andi(t, t, 63)
        self.or_(u, u, t)
        self.lui(t, tag)
        self.or_(u, u, t)
        self.sw(u, 0, 26)
        self.csrrs(t, tval, 0)
        self.sw(t, 4, 26)
        self.sw(10, 8, 26)
        self.addi(26, 26, 12)
        self.csrrs(t, epc, 0)
        self.andi(u, u, 0xff)
        self.addi(u, u, -128)
        self.bge(u, 0, name + " irq")
        self.addi(t, t, 4)
        self.addi(u, u, 128 - 12)
        self.beq(u, 0, name + " fetch")
        self.addi(u, u, 12 - 1)
        self.bne(u, 0, name + " back")
        self.label(name + " fetch")
        self.addi(t, 23, 0)
        self.j(name + " back")
        self.label(name + " irq")                                      # an interrupt is served by disabling it
        self.addi(10, 0, 1)
        self.sll(u, 10, u)
        self.csrrc(0, 0x304 if name == "m" else 0x104, u)
        self.label(name + " back")
        if name == "m":
            self.beq(24, 0, "stay")
            self.li(17, 0x1800)
            self.csrrs(0, 0x300, 17)
            self.slli(t, t, 10)                                        # from the U-mode map of the code to its physical address
            self.srli(t, t, 10)
            self.label("stay")
        self.csrrw(0, epc, t)
        back()

    def map(self, page, address, flags, table=TABLE):
        self.pages[table][page] = pte(address, flags)

    def go(self, mode, name):
        """To U (0) or S (1) with mret"""
        self.li(5, 0x1800)
        self.csrrc(0, 0x300, 5)
        self.li(5, mode << 11)
        self.csrrs(0, 0x300, 5)
        self.li(5, name)
        self.lui(6, 0 if mode else UCODE)
        self.add(5, 5, 6)
        self.csrrw(0, 0x341, 5)
        self.mret()
        self.label(name)

    def say(self, value=None):
        if value is not None:
            self.li(10, value)
        self.ecall()

    def to_m(self):
        self.addi(24, 0, 1)
        self.ecall()
        self.addi(24, 0, 0)

    def read(self, address):
        self.li(10, 0)
        self.li(5, address)
        self.lw(10, 0, 5)
        self.ecall()

    def write(self, address, value):
        self.li(5, address)
        self.li(6, value)
        self.sw(6, 0, 5)

    def bits(self, csr, set_=0, clear=0):
        for op, v in ((self.csrrc, clear), (self.csrrs, set_)):
            if v:
                self.li(5, v)
                op(0, csr, 5)

    def end(self):
        self.to_m()
        self.csrrwi(0, 0x7c0, 1)
        self.ebreak()


def permissions():
    c = Case()
    for i, flags in enumerate((RW, V | R | AD, V | X | AD, RW | U, V | W | AD, RW & ~V, RW & ~A, RW & ~D)):
        c.map(i, at(P5), flags)
    c.pages[P5][0] = 0x55
    c.go(1, "s mode")
    for i in range(8):
        c.read(VA + 0x1000 * i)
    for i in range(8):
        c.write(VA + 0x1000 * i, 0x60 + i)
    c.read(VA)
    c.end()
    ok, no = [(M | 9, 0, 0x55)], lambda i, x=0: [(M | LOAD, VA + 0x1000 * i, x), (M | 9, 0, x)]
    stores = [(M | STORE, VA + 0x1000 * i, 0) for i in range(1, 8)]
    return c, ok + ok + no(2) + no(3) + no(4) + no(5) + no(6) + ok + [(a, b, 0x55) for a, b, _ in stores] + [(M | 9, 0, 0x60)] * 2


def sum_and_mxr():
    c = Case()
    c.map(0, at(P5), RW | U)
    c.map(1, at(P5), V | X | A)
    c.map(2, 0, V | R | X | A | U)
    c.pages[P5][0] = 0x77
    c.go(1, "s mode")
    c.read(VA)                                                        # U page, SUM = 0
    c.bits(0x100, 1 << 18)
    c.read(VA)
    c.read(VA + 0x1000)                                               # execute only, MXR = 0
    c.bits(0x100, 1 << 19)
    c.read(VA + 0x1000)
    c.li(23, "after")
    c.li(5, VA + 0x2000)                                              # S-mode never executes a U page, also with SUM
    c.jalr(0, 5, 0)
    c.label("after")
    c.end()
    return c, [(M | LOAD, VA, 0), (M | 9, 0, 0), (M | 9, 0, 0x77), (M | LOAD, VA + 0x1000, 0), (M | 9, 0, 0), (M | 9, 0, 0x77), (M | FETCH, VA + 0x2000, 0x77), (M | 9, 0, 0x77)]


def user_mode():
    c = Case(medeleg=1 << 8 | 1 << LOAD)
    c.map(0, at(P5), RW | U)
    c.map(1, at(P6), RW)
    c.go(0, "u mode")
    c.write(VA + 8, 0x31)
    c.read(VA + 8)                                                    # ecall from U-mode: delegated
    c.read(VA + 0x1000)                                               # S page: load fault delegated, store fault not
    c.write(VA + 0x1000, 1)
    c.csrrs(10, 0x100, 0)                                             # sstatus is not for U-mode
    c.li(23, "after")
    c.lui(6, UCODE)
    c.add(23, 23, 6)
    c.li(5, "after")                                                  # the S-mode map of the code
    c.jalr(0, 5, 0)
    c.label("after")
    c.li(10, 0x32)
    c.addi(24, 0, 1)
    c.word(0)                                                         # illegal instruction: the way to M-mode, since ecall is delegated
    c.csrrwi(0, 0x7c0, 1)
    c.ebreak()
    return c, [(S | 8, 0, 0x31), (S | LOAD, VA + 0x1000, 0), (S | 8, 0, 0), (M | STORE, VA + 0x1000, 0), (M | 2, 0x10002573, 0), (M | FETCH, ("after",), 0), (M | 2, 0, 0x32)]


def megapages():
    c = Case()
    c.pages[ROOT][200] = pte(RAM, V | R | A)
    c.pages[ROOT][201] = pte(RAM + 0x1000, V | R | A)                 # low 10 bits of the page number are not 0
    c.pages[ROOT][202] = pte(at(TABLE), V | A)                        # A in a pointer is reserved
    c.map(3, at(TABLE2), V)                                           # a pointer in the last level
    c.pages[P6][9] = 0x99
    c.go(1, "s mode")
    c.read(200 << 22 | 0x6024)
    c.read(201 << 22 | 0x5024)
    c.read(202 << 22)
    c.read(VA + 0x3000)
    c.read(203 << 22)
    c.end()
    out = [(M | 9, 0, 0x99)]
    for va in (201 << 22 | 0x5024, 202 << 22, VA + 0x3000, 203 << 22):
        out += [(M | LOAD, va, 0), (M | 9, 0, 0)]
    return c, out + [(M | 9, 0, 0)]


def physical_errors():
    c = Case()
    c.map(0, 0x20000000, RW)                                          # nothing there
    c.map(1, 0, V | R | A)                                            # the instruction memory has no load port
    c.pages[TABLE][2] = 1 << 30 | pte(at(P5), RW)                     # physical address above 32 bits
    c.pages[ROOT][200] = pte(0x20000000, V)                           # table outside the memory
    c.pages[ROOT][201] = pte(DEV, V)                                  # table in the devices
    c.go(1, "s mode")
    vas = [VA, VA + 0x1000, VA + 0x2000, 200 << 22, 201 << 22]
    for va in vas:
        c.read(va)
    c.write(vas[3], 1)
    c.read(vas[1] + 2)                                                # misaligned comes before the page
    c.end()
    return c, [v for va in vas for v in ((M | 5, va, 0), (M | 9, 0, 0))] + [(M | 7, vas[3], 0), (M | 4, vas[1] + 2, 0), (M | 9, 0, 0), (M | 9, 0, 0)]


def table_protected():
    """PMP entry 0 takes the page tables away from S-mode: every walk ends in an access fault, M-mode still reads them."""
    c = Case()
    c.map(0, at(P5), RW)
    c.li(5, at(TABLE) >> 2 | 0x1ff)
    c.csrrw(0, 0x3b0, 5)
    c.csrrwi(0, 0x3a0, 0x18)
    c.go(1, "s mode")
    c.read(VA)
    c.to_m()
    c.li(5, at(TABLE))
    c.lw(10, 0, 5)
    c.ecall()
    c.csrrwi(0, 0x3a0, 0)
    c.go(1, "again")
    c.read(VA)
    c.to_m()
    c.csrrwi(0, 0x3a0, 0x18)                                          # a PMP write also empties the TLB (stricter than the specification asks)
    c.go(1, "protected again")
    c.read(VA)
    c.end()
    p, bad = pte(at(P5), RW), [(M | 5, VA, 0), (M | 9, 0, 0), (M | 9, 0, 0)]
    return c, bad + [(M | 11, 0, p), (M | 9, 0, 0), (M | 9, 0, 0)] + bad


def more_rights():
    """An entry that gets more rights needs no sfence.vma: the fault is decided from memory, and the old TLB entry is replaced."""
    c = Case()
    c.map(0, at(P5), RW & ~D)
    c.pages[P5][0] = 0x58
    c.go(1, "s mode")
    c.read(VA)
    c.write(VA, 0x59)                                                 # D = 0
    c.write(at(TABLE), pte(at(P5), RW))
    c.write(VA, 0x5a)
    c.read(VA)
    c.end()
    return c, [(M | 9, 0, 0x58), (M | STORE, VA, 0x58), (M | 9, 0, 0x5a), (M | 9, 0, 0x5a)]


def counters():
    """instret for U-mode needs its bit in mcounteren and in scounteren, for S-mode the one in mcounteren."""
    c = Case()
    instret = 0xc0202073                                              # csrr x0, instret

    def look(mode, m, s):
        c.li(5, m)
        c.csrrw(0, 0x306, 5)
        c.li(5, s)
        c.csrrw(0, 0x106, 5)
        c.go(mode, f"mode {mode}{m}{s}")
        c.word(instret)
        c.li(10, 0x10 * m + s)
        c.to_m()
    c.li(10, 0)
    for mode, m, s in ((1, 0, 4), (1, 4, 0), (0, 4, 0), (0, 0, 4), (0, 3, 3), (0, 4, 4)):
        look(mode, m, s)
    c.csrrwi(0, 0x7c0, 1)
    c.ebreak()
    bad = lambda x: (M | 2, instret, x)
    return c, [bad(0), (M | 9, 0, 0x04), (M | 9, 0, 0x40), bad(0x40), (M | 8, 0, 0x40), bad(0x40), (M | 8, 0, 0x04), bad(0x04), (M | 8, 0, 0x33), (M | 8, 0, 0x44)]


def new_map():
    """A changed entry holds after sfence.vma; a new root holds at once."""
    c = Case()
    for table, page in ((TABLE, P5), (TABLE2, P6)):
        c.map(0, at(page), RW, table)
    c.pages[P5][0], c.pages[P6][0] = 0x50, 0x60
    c.go(1, "s mode")
    c.read(VA)
    c.write(at(TABLE), pte(at(P6), RW))
    c.sfence()
    c.read(VA)
    c.write(at(TABLE), pte(at(P5), RW))
    c.li(5, VA)
    c.sfence(5, 0)                                                    # one address
    c.read(VA)
    c.li(5, 1 << 31 | at(ROOT2) >> 12)
    c.csrrw(0, 0x180, 5)
    c.read(VA)
    c.csrrw(0, 0x180, 0)                                              # translation off: the same address is physical, and nothing is there
    c.read(VA)
    c.end()
    return c, [(M | 9, 0, v) for v in (0x50, 0x60, 0x50, 0x60)] + [(M | 5, VA, 0), (M | 9, 0, 0), (M | 9, 0, 0)]


def many_pages():
    """24 pages in turn, three times: more than the TLB holds"""
    c = Case()
    for i in range(24):
        c.map(i, at(P5 + i % 2), RW)
    for i in range(24):
        c.pages[P5 + i % 2][i] = 1 << i
    c.go(1, "s mode")
    c.addi(10, 0, 0)
    c.addi(7, 0, 3)
    c.label("round")
    c.li(5, VA)
    c.addi(8, 0, 24)
    c.label("page")
    c.lw(6, 0, 5)
    c.add(10, 10, 6)
    c.lui(6, 0x1000)
    c.addi(6, 6, 4)
    c.add(5, 5, 6)
    c.addi(8, 8, -1)
    c.bne(8, 0, "page")
    c.addi(7, 7, -1)
    c.bne(7, 0, "round")
    c.ecall()
    c.end()
    return c, [(M | 9, 0, 3 * 0xffffff)] * 2


def interrupts():
    c = Case(mideleg=0x222)
    c.li(5, 0x222)
    c.csrrw(0, 0x304, 5)
    c.csrrwi(0, 0x344, 2)                                             # SSIP: delegated, so not taken in M-mode
    c.say(1)
    c.go(1, "s mode")
    c.say(2)                                                          # SIE = 0
    c.csrrsi(0, 0x100, 2)                                             # SIE = 1: taken here, x10 = 1 afterwards
    c.ecall()
    c.to_m()
    c.li(5, 0x222)
    c.csrrs(0, 0x344, 5)                                              # all three
    c.csrrs(0, 0x304, 5)
    c.li(10, 3)
    c.go(0, "u mode")                                                 # taken in U-mode whatever SIE is: 9, then 1, then 5
    c.ecall()
    c.end()
    irq = lambda i, x: (S | IRQ | i, 0, x)
    return c, [(M | 11, 0, 1), (M | 9, 0, 2), irq(1, 2), (M | 9, 0, 1), (M | 9, 0, 1), irq(9, 3), irq(1, 1), irq(5, 1), (M | 8, 0, 1), (M | 8, 0, 1)]


def machine_first():
    """The same interrupts not delegated: M-mode takes them in the order of the specification, S-mode cannot block them."""
    c = Case()
    c.li(5, 0x222)
    c.csrrw(0, 0x304, 5)
    c.csrrw(0, 0x344, 5)
    c.li(10, 4)
    c.go(1, "s mode")
    c.csrrs(10, 0x144, 0)                                             # sip shows delegated bits only
    c.ecall()
    c.end()
    irq = lambda i, x: (M | IRQ | i, 0, x)
    return c, [irq(9, 4), irq(1, 1), irq(5, 1), (M | 9, 0, 0), (M | 9, 0, 0)]


def trapped_instructions():
    """TVM, TSR and TW make satp, sfence.vma, sret and wfi illegal in S-mode; in U-mode they always are."""
    c = Case()
    satp, sfence, sret, wfi = 0x18002573, 0x12000073, 0x10200073, 0x10500073
    c.bits(0x300, 1 << 20 | 1 << 21 | 1 << 22)
    c.go(1, "s mode")
    c.li(10, 5)
    for w in (satp, sfence, sret, wfi):
        c.word(w)
    c.to_m()
    c.bits(0x300, 0, 1 << 20 | 1 << 21 | 1 << 22)
    c.go(0, "u mode")
    for w in (satp, sfence, sret, wfi):
        c.word(w)
    c.end()
    bad = [(M | 2, w, 5) for w in (satp, sfence, sret, wfi)]
    return c, bad + [(M | 9, 0, 5)] + bad + [(M | 8, 0, 5)]


def machine_as_supervisor():
    """MPRV = 1: loads of M-mode use the page tables and the rights of MPP."""
    c = Case()
    c.map(0, at(P5), RW)
    c.map(1, at(P6), RW | U)
    c.pages[P5][0], c.pages[P6][0] = 0x51, 0x61

    def look(mode, address):
        c.li(10, 0)
        c.bits(0x300, mode << 11 | 1 << 17, 0x1800)
        c.li(5, address)
        c.lw(10, 0, 5)
        c.bits(0x300, 0, 1 << 17)
        c.ecall()
    for mode in (0, 1):
        look(mode, VA)
        look(mode, VA + 0x1000)
    look(3, VA)
    c.end()
    fault = lambda va, cause=LOAD: [(M | cause, va, 0), (M | 11, 0, 0)]
    good = lambda v: [(M | 11, 0, v)]
    return c, fault(VA) + good(0x61) + good(0x51) + fault(VA + 0x1000) + fault(VA, 5) + good(0)


def two_processes():
    """A small S-mode kernel: two U-mode processes with the same addresses and their own pages take turns, 5 each."""
    c = Case(medeleg=1 << 8)
    c.map(0, at(P5), RW | U)
    c.map(0, at(P6), RW | U, TABLE2)
    c.li(10, "kernel")
    c.csrrw(0, 0x105, 10)
    c.li(8, 1 << 31 | at(ROOT) >> 12)                                 # x8, x9: satp of the running and of the waiting process
    c.li(9, 1 << 31 | at(ROOT2) >> 12)
    c.li(7, 10)
    c.go(0, "process")
    c.li(5, VA)
    c.lw(10, 0, 5)                                                    # counter in the memory of the process, plus 3 per turn
    c.addi(10, 10, 3)
    c.sw(10, 0, 5)
    c.ecall()
    c.align(4)
    c.label("kernel")
    c.xor(8, 8, 9)
    c.xor(9, 8, 9)
    c.xor(8, 8, 9)
    c.csrrw(0, 0x180, 8)
    c.li(5, "process")
    c.lui(6, UCODE)
    c.add(5, 5, 6)
    c.csrrw(0, 0x141, 5)
    c.addi(7, 7, -1)
    c.beq(7, 0, "done")
    c.sret()
    c.label("done")
    c.li(5, at(P5))
    c.lw(10, 0, 5)
    c.ecall()                                                         # from S-mode, not delegated
    c.li(5, at(P6))
    c.lw(10, 0, 5)
    c.ecall()
    c.end()
    return c, [(M | 9, 0, 15), (M | 9, 0, 15 + 100), (M | 9, 0, 115)]


def halt_mode_above_4_gb():
    """The halt mode of H2T (CSR 0x7c0 = 1) has no limit of the instruction memory, but an address above 32 bits still stops the core."""
    c = Case()
    c.map(0, 0, RX | 1 << 30)                                         # 4 GB + 0: would read address 0
    c.say(7)
    c.li(5, VA)
    c.csrrw(0, 0x341, 5)
    c.bits(0x300, 1 << 11, 0x1800)
    c.csrrwi(0, 0x7c0, 1)
    c.mret()                                                          # halts here; the model compares cause and address
    return c, [(M | 11, 0, 7)]


def main(sim):
    out = {}
    for case in (permissions, sum_and_mxr, user_mode, megapages, physical_errors, table_protected, more_rights, counters, new_map, many_pages, interrupts, machine_first, trapped_instructions,
                 machine_as_supervisor, two_processes, halt_mode_above_4_gb):
        c, want = case()
        if case is two_processes:
            c.pages[P6][0] = 100
        words = c.words()
        want = [tuple(c.labels[v[0]] if isinstance(v, tuple) else v for v in w) for w in want]
        with tempfile.TemporaryDirectory() as d:
            try:
                n, hart = lockstep.run(sim, d, words, [w for p in c.pages for w in p], 1, 200000, 0, 0, 0, smode=True, dmem_bytes=0x8000)
                ram = [int.from_bytes(hart.ram[i:i + 4], "little") for i in range(LOG - RAM, LOG - RAM + 0x400, 4)]
                got = [tuple(ram[i:i + 3]) for i in range(0, 3 * len(want), 3)]
                more = ram[3 * len(want)]
                out[case.__name__] = {"events": n, "traps": len(want), "pass": got == want and not more}
                if got != want or more:
                    i = next((i for i, (a, b) in enumerate(zip(got, want)) if a != b), len(want))
                    out[case.__name__]["first difference"] = [i, [hex(v) for v in (got + [(more,)])[i]], [hex(v) for v in (want + [()])[i]]]
            except lockstep.model.Mismatch as e:
                out[case.__name__] = {"pass": False, "error": str(e)[:300]}
    print(json.dumps({"cases": out, "pass": all(v["pass"] for v in out.values())}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
