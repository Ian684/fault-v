"""Reference model of the P9 cores and lock-step check of a trace of cosim.cpp.

Written from the unprivileged and privileged ISA manuals, spec/h2t_arch.md and the CLIC v0.9 text, not from the RTL. The model executes
every instruction itself; from the trace it takes only what comes from outside: the interrupt lines, device read data and the cycle
numbers at which an instruction retired and at which an interrupt could have been taken.
"""
from collections import Counter
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "final/design"))
import reference as dsp  # noqa: E402

M32 = 0xffffffff
DSP = list(dsp.OPS)


def sx(v, n):
    v &= (1 << n) - 1
    return v - (1 << n) if v >> n - 1 else v


class Trap(Exception):
    def __init__(self, cause, tval):
        self.cause, self.tval = cause, tval & M32


class Mismatch(Exception):
    pass


class Clic:
    """Gateways, registers and ranking for the ids below 32. The state is the one during cycle `now` of the hart."""
    IDS, SOURCES = 0x01ff0888, 0x01fe0888       # id 16 is the software interrupt: no line

    def __init__(self, ctlbits):
        self.ones = (1 << 8 - ctlbits) - 1
        self.line = self.last = self.latch = self.ie = self.edge = self.neg = self.shv = self.nlbits = 0
        self.ctl = [self.ones if self.IDS >> i & 1 else 0 for i in range(32)]

    def active(self):
        return (self.line ^ self.neg) & self.IDS

    def ip(self):
        return self.latch & self.edge | self.active() & ~self.edge

    def best(self):
        """(id, level, hardware vectored) of the highest-ranked pending and enabled interrupt."""
        p, r = self.ip() & self.ie, None
        for i in range(32):
            if p >> i & 1 and (r is None or self.ctl[i] >= self.ctl[r]):
                r = i
        if r is None:
            return None
        keep = 0xff00 >> self.nlbits & 0xff
        return r, self.ctl[r] & keep | 0xff & ~keep | self.ones, self.shv >> r & 1

    def clock(self, lines, write_ip=None, taken=None):
        now, last = self.active(), self.last
        for i in range(32):
            b = 1 << i
            if not self.IDS & b:
                continue
            if not self.edge & b:
                new = now & b
            elif now & b and not last & b:
                new = b
            elif write_ip is not None:
                new = write_ip & b
            else:
                new = 0 if taken == i else self.latch & b
            self.latch = self.latch & ~b | new
        self.last, self.line = now, lines & self.SOURCES

    def read(self, sel, second):
        if 0x1000 <= sel < 0x1400:
            v = 0
            for j in range(4):
                i = 4 * (sel - 0x1000) + j
                if i < 32 and self.IDS >> i & 1:
                    v |= (0xc0 | (self.neg >> i & 1) << 2 | (self.edge >> i & 1) << 1 | self.shv >> i & 1 if second else self.ctl[i]) << 8 * j
            return v
        if 0x1400 <= sel < 0x1480:
            return 0 if sel != 0x1400 else self.ie if second else self.ip()
        if 0x1480 <= sel < 0x14a0:
            return 0
        if sel == 0x14a0:
            return 0 if second else self.nlbits
        return None

    def write(self, sel, second, v):
        """Everything except clicintip, which `clock` writes."""
        if 0x1000 <= sel < 0x1008:
            for j in range(4):
                i, b, x = 4 * (sel - 0x1000) + j, 1 << 4 * (sel - 0x1000) + j, v >> 8 * j & 0xff
                if not self.IDS & b:
                    continue
                if second:
                    for name, bit in (("shv", 1), ("edge", 2), ("neg", 4)):
                        setattr(self, name, getattr(self, name) & ~b | (b if x & bit else 0))
                else:
                    self.ctl[i] = x | self.ones
        elif sel == 0x1400 and second:
            self.ie = v & self.IDS
        elif sel == 0x14a0 and not second and v & 15 <= 8:
            self.nlbits = v & 15


class Hart:
    BUS_ERROR = 0x10007008          # two words of the data memory that the bench answers with an error

    def __init__(self, imem, dmem, dmem_bytes=0x4000, clic=None, smode=False, imem_bytes=0x4000):
        self.IMEM_BYTES = imem_bytes
        self.imem, self.ram = list(imem), bytearray(dmem_bytes)
        for i, w in enumerate(dmem):
            self.ram[4 * i:4 * i + 4] = w.to_bytes(4, "little")
        self.x, self.pc, self.priv = [0] * 32, 0, 3
        self.halt_mode, self.now, self.lines, self.changes = 1, 0, 0, []
        self.history = [(0, 0)]         # (cycle, lines from then on); a pipelined core decides about interrupts before older instructions retire
        self.mie = self.mtvec = self.mcounteren = self.mscratch = self.mepc = self.mtval = 0
        self.MIE = self.MPIE = self.MPRV = self.TW = 0
        self.MPP = 3
        self.c_int = self.c_code = 0
        self.cyc_at, self.cyc_val, self.cyc_seen, self.instret = 0, 0, None, 0
        self.cfg, self.paddr = [0] * 16, [0] * 16
        self.c = Clic(clic) if clic else None
        self.clic_en = self.clic = self.mil = self.mpil = self.minhv = self.th = self.mtvt = self.sel = 0
        self.table = False          # the next fetch reads the vector table
        self.smode, self.s_en, self.TVM, self.TSR = smode, 0, 0, 0
        self.supervisor_off()
        self.seen = Counter()
        self.write_ip = self.taken = self.config = None

    # ---- time and interrupt lines
    def advance(self, cycle):
        while self.now < cycle:
            self.edge()

    def edge(self):
        """The clock edge that ends cycle `now`."""
        if self.c:
            self.c.clock(self.lines, self.write_ip, self.taken)
            if self.config:                 # the gateways of this edge still see the old settings
                self.c.write(*self.config)
        self.write_ip = self.taken = self.config = None
        self.now += 1
        while self.changes and self.changes[0][0] <= self.now:
            self.lines = self.changes.pop(0)[1]
            self.history.append((self.now, self.lines))

    def supervisor_off(self):
        self.SIE = self.SPIE = self.SPP = self.SUM = self.MXR = self.TVM = self.TSR = 0
        self.medeleg = self.mideleg = self.stvec = self.scounteren = self.sscratch = self.sepc = self.scause = self.stval = self.satp = 0
        self.soft = self.mfiom = self.sfiom = 0         # soft: the writable bits SSIP, STIP and SEIP of mip

    def mip(self):
        return self.lines & 0x888 | (self.lines & 0x200 | self.soft if self.s_en else 0)

    def wake(self):
        """The cause for which wfi ends; `interrupt` adds the global enable."""
        if self.clic:
            b = self.c.best()
            if b and b[1] > (max(self.mil, self.th) if self.priv == 3 else 0):
                return b
            return None
        return self.first(self.mip() & self.mie)

    def first(self, p):
        return next(((i, 0, 0) for i in (11, 3, 7, 9, 1, 5) if p >> i & 1), None)

    def interrupt(self):
        if self.halt_mode:
            return None
        if self.s_en:
            p = self.mip() & self.mie
            m = self.first(p & ~self.mideleg) if self.priv < 3 or self.MIE else None
            return m or (self.first(p & self.mideleg) if self.priv == 0 or (self.priv == 1 and self.SIE) else None)
        return None if self.priv == 3 and not self.MIE else self.wake()

    # ---- memory
    def allowed(self, a, perm, priv):
        """PMP; perm: 1 read, 2 write, 4 execute."""
        w = a >> 2
        for i in range(16):
            mode, at, low = self.cfg[i] >> 3 & 3, self.paddr[i], self.paddr[i - 1] if i else 0
            size = (at ^ at + 1) + 1 if mode == 3 else 1
            if (mode == 1 and low <= w < at) or (mode >= 2 and at // size == w // size):
                return bool(self.cfg[i] & perm) or (priv == 3 and not self.cfg[i] & 0x80)
        return priv == 3

    def translated(self, priv):
        return self.satp >> 31 and priv != 3

    def translate(self, va, perm, priv):
        """Sv32 (privileged ISA 12.3.2) with page faults for A = 0 and D = 0 (Svade); perm as in `allowed`. Returns the 34-bit address."""
        page, access = {1: (13, 5), 2: (15, 7), 4: (12, 1)}[perm]
        base = (self.satp & 0x3fffff) << 12
        for level in (1, 0):
            at = base + 4 * (va >> 12 + 10 * level & 1023)
            if not 0x10000000 <= at < 0x10000000 + len(self.ram) or at & ~7 == self.BUS_ERROR or not self.allowed(at, 1, 1):
                raise Trap(access, va)
            pte = int.from_bytes(self.ram[at - 0x10000000:][:4], "little")
            v, r, w, x, u, _, a, d = (pte >> i & 1 for i in range(8))
            if not v or (w and not r):
                raise Trap(page, va)
            if r or x:
                break
            if d or a or u or level == 0:           # no leaf at the last level; D, A and U of a pointer are reserved
                raise Trap(page, va)
            base = pte >> 10 << 12
        ok = {1: r or (self.MXR and x), 2: w, 4: x}[perm]
        mode = u if priv == 0 else not u or (self.SUM and perm != 4)
        low = 12 + 10 * level
        if not ok or not mode or (level and pte >> 10 & 1023) or not a or (perm == 2 and not d):
            raise Trap(page, va)
        self.seen[f"{'megapage' if level else 'page'} {'US'[priv]} {perm}"] += 1
        return pte >> 10 << 12 & ~((1 << low) - 1) | va & (1 << low) - 1

    def fetch(self, va):
        a = self.translate(va, 4, self.priv) if self.translated(self.priv) else va
        if (a >= self.IMEM_BYTES and not self.halt_mode) or a >> 32 or not self.allowed(a, 4, self.priv):
            raise Trap(1, va)
        if a & 3:
            raise Trap(0, va)
        return self.imem[a >> 2] if a >> 2 < len(self.imem) else 0

    def data(self, va, size, store, ev):
        """Checks one access; returns its physical address, None for a device."""
        c, a = 6 if store else 4, va
        priv = self.MPP if self.priv == 3 and self.MPRV else self.priv
        controller = a >> 16 == 0x200 or a >> 22 == 0x30
        if a % size and (self.translated(priv) or not controller):
            raise Trap(c, va)
        if self.translated(priv):
            a = self.translate(va, 2 if store else 1, priv)
        ram, dev = 0x10000000 <= a < 0x10000000 + len(self.ram), a >> 12 == 0x40000
        if not (ram or dev) or not self.allowed(a, 2 if store else 1, priv) or (dev and a & 0xf00 == 0x100) or a & ~7 == self.BUS_ERROR:
            raise Trap(c + 1, va)
        return a if ram else None

    # ---- CSRs
    def status(self):
        return (self.MIE << 3 | self.MPIE << 7 | self.MPP << 11 | self.MPRV << 17 | self.TW << 21 | self.SIE << 1 | self.SPIE << 5 | self.SPP << 8 |
                self.SUM << 18 | self.MXR << 19 | self.TVM << 20 | self.TSR << 22)

    def cause(self):
        if self.clic:
            return self.c_int << 31 | self.minhv << 30 | self.MPP << 28 | self.MPIE << 27 | self.mpil << 16 | self.c_code
        return self.c_int << 31 | self.c_code

    def cycles(self):
        return self.cyc_seen if self.cyc_seen is not None else self.cyc_val + self.now - self.cyc_at & (1 << 64) - 1

    def mnxti(self, pil):
        b = self.c.best() if self.clic else None
        return b if b and not b[2] and b[1] > pil and b[1] > self.th else None

    def read(self, n, f3, rd, rs1):
        """Value of CSR n, None if it does not exist or the instruction form is reserved."""
        if self.s_en:
            s = {0x100: self.status() & 0xc0122, 0x104: self.mie & self.mideleg, 0x105: self.stvec, 0x106: self.scounteren, 0x10a: self.sfiom,
                 0x140: self.sscratch, 0x141: self.sepc, 0x142: self.scause, 0x143: self.stval, 0x144: self.mip() & self.mideleg, 0x180: self.satp,
                 0x302: self.medeleg, 0x303: self.mideleg, 0x312: 0, 0x30a: self.mfiom, 0x301: 0x40941100}
            if n in s:
                return s[n]
        if n == 0x7c1 and self.smode:
            return self.s_en << 1
        if n in (0xf11, 0xf12, 0xf14, 0xf15, 0x310, 0x30a, 0x31a, 0x320) or 0x323 <= n <= 0x33f:
            return 0
        if n >> 8 in (0xb, 0xc) and n >> 5 & 3 == 0 and n & 31 >= 3:
            return 0
        if 0x3a0 <= n < 0x3a4:
            return int.from_bytes(bytes(self.cfg[4 * (n & 3):4 * (n & 3) + 4]), "little")
        if 0x3b0 <= n < 0x3c0:
            return self.paddr[n & 15]
        if n in (0xb00, 0xb80, 0xc00, 0xc80):
            return self.cycles() >> (32 if n & 0x80 else 0) & M32
        if n in (0xb02, 0xb82, 0xc02, 0xc82):
            return self.instret >> (32 if n & 0x80 else 0) & M32
        if n in (0xc01, 0xc81):
            return self.now >> (32 if n & 0x80 else 0) & M32
        if self.clic_en:
            if n == 0x345:
                if f3 not in (2, 6, 7):
                    return None
                b = self.mnxti(self.x[rs1] >> 16 & 0xff if f3 == 2 and rs1 else self.mpil)
                return self.mtvt + 4 * b[0] if b else 0
            if n in (0x348, 0x349):
                if f3 != 1 or not rd or not rs1:
                    return None
                return self.mscratch if self.swaps(n) else self.x[rs1]
            if n in (0x351, 0x352):
                return self.c.read(self.sel, n == 0x352)
            if n in (0x353, 0x355, 0x356, 0x357):
                return None if self.c.read(self.sel, False) is None else 0
            if n in (0x307, 0x347, 0x350, 0xfb1):
                return {0x307: self.mtvt, 0x347: self.th, 0x350: self.sel, 0xfb1: self.mil << 24}[n]
        if n == 0x7c1 and self.c:
            return self.clic_en
        off = self.clic
        return {0xf13: 0x20001, 0x300: self.status(), 0x301: 0x40901100, 0x304: 0 if off else self.mie, 0x305: self.mtvec, 0x306: self.mcounteren,
                0x340: self.mscratch, 0x341: self.mepc, 0x342: self.cause(), 0x343: self.mtval, 0x344: 0 if off else self.mip(), 0x7c0: self.halt_mode}.get(n)

    def swaps(self, n):
        return self.MPP != 3 if n == 0x348 else (self.mpil == 0) != (self.mil == 0)

    def write(self, n, v, f3, rs1):
        if n == 0x300:
            self.MIE, self.MPIE, self.MPRV, self.TW = v >> 3 & 1, v >> 7 & 1, v >> 17 & 1, v >> 21 & 1
            if v >> 11 & 3 in ((0, 1, 3) if self.s_en else (0, 3)):
                self.MPP = v >> 11 & 3
            if self.s_en:
                self.TVM, self.TSR = v >> 20 & 1, v >> 22 & 1
                self.write(0x100, v, f3, rs1)
        elif n == 0x100:
            self.SIE, self.SPIE, self.SPP, self.SUM, self.MXR = v >> 1 & 1, v >> 5 & 1, v >> 8 & 1, v >> 18 & 1, v >> 19 & 1
        elif n == 0x104:
            self.mie = self.mie & ~self.mideleg | v & self.mideleg
        elif n == 0x144:
            self.soft = self.soft & ~(self.mideleg & 2) | v & self.mideleg & 2
        elif n == 0x344 and self.s_en:
            self.soft = v & 0x222
        elif n in (0x105, 0x141):
            setattr(self, "stvec" if n == 0x105 else "sepc", v & ~3)
        elif n in (0x106, 0x140, 0x142, 0x143, 0x302, 0x303, 0x10a):
            name, mask = {0x106: ("scounteren", 7), 0x140: ("sscratch", M32), 0x142: ("scause", 0x8000000f), 0x143: ("stval", M32), 0x302: ("medeleg", 0xb3ff),
                          0x303: ("mideleg", 0x222), 0x10a: ("sfiom", 1)}[n]
            setattr(self, name, v & mask)
        elif n == 0x30a and self.s_en:
            self.mfiom = v & 1
        elif n == 0x180:
            self.satp = v & 0x803fffff
        elif n == 0x7c1 and self.smode:
            self.s_en = v >> 1 & 1
            if not self.s_en:
                self.supervisor_off()
                self.mie &= 0x888
                self.MPP = 0 if self.MPP == 1 else self.MPP
        elif n == 0x304 and not self.clic:
            self.mie = v & (0xaaa if self.s_en else 0x888)
        elif n == 0x305:
            on = self.clic_en and v & 3 == 3
            self.mtvec = v & ~63 | 3 if on else v & ~3
            self.clic = int(on)
            if not on:
                self.mpil = self.minhv = self.mil = 0
        elif n == 0x306:
            self.mcounteren = v & 7
        elif n == 0x340:
            self.mscratch = v
        elif n == 0x341:
            self.mepc = v & ~3
        elif n == 0x342:
            self.c_int, self.c_code = v >> 31, v & 15
            if self.clic:
                self.c_code, self.minhv, self.MPIE, self.mpil = v & 31, v >> 30 & 1, v >> 27 & 1, v >> 16 & 0xff
                if v >> 28 & 3 in (0, 3):
                    self.MPP = v >> 28 & 3
        elif n == 0x343:
            self.mtval = v
        elif n == 0x7c0:
            self.halt_mode = v & 1
        elif n == 0x7c1:
            if self.clic and not v & 1:
                self.mtvec &= ~63
            if not v & 1:
                self.clic = self.mpil = self.minhv = self.mil = 0
            self.clic_en = v & 1
        elif n in (0xb00, 0xb80):
            old = self.cycles_now()
            self.cyc_val = old & M32 | v << 32 if n == 0xb80 else old & M32 << 32 | v
            self.cyc_at, self.wrote_cycle = self.now + 1, self.cyc_val
        elif n in (0xb02, 0xb82):
            self.instret = (self.instret & M32 | v << 32 if n == 0xb82 else self.instret & M32 << 32 | v)
            self.wrote_instret = True
        elif 0x3a0 <= n < 0x3a4:
            for j in range(4):
                i, b = 4 * (n & 3) + j, v >> 8 * j & 0x9f
                if not self.cfg[i] & 0x80:
                    self.cfg[i] = b & ~2 if b & 3 == 2 else b
        elif 0x3b0 <= n < 0x3c0:
            i = n & 15
            above = self.cfg[i + 1] if i < 15 else 0
            if not self.cfg[i] & 0x80 and not (above & 0x80 and above >> 3 & 3 == 1):
                self.paddr[i] = v
        elif n == 0x307:
            self.mtvt = v & ~127
        elif n == 0x347:
            self.th = v & 0xff
        elif n in (0x348, 0x349):
            if self.swaps(n):
                self.mscratch = v
                self.seen["swapped" if n == 0x348 else "swapped by level"] += 1
        elif n == 0x350:
            self.sel = v & 0x1fff
        elif n == 0x351 and self.sel == 0x1400:
            self.write_ip = v
        elif n in (0x351, 0x352):
            self.config = self.sel, n == 0x352, v

    def cycles_now(self):
        return self.cyc_val + self.now - self.cyc_at & (1 << 64) - 1

    def csr(self, insn):
        n, f3, rd, rs1 = insn >> 20, insn >> 12 & 7, insn >> 7 & 31, insn >> 15 & 31
        writes = f3 & 3 == 1 or rs1 != 0
        old = self.read(n, f3, rd, rs1)
        bad = old is None or (writes and n >> 10 == 3) or n >> 8 & 3 > self.priv
        open_ = self.mcounteren & (self.scounteren if self.s_en and self.priv == 0 else 7)
        if self.priv != 3 and n >> 8 == 0xc and n >> 5 & 3 == 0 and not (n & 31 < 3 and open_ >> (n & 31) & 1):
            bad = True
        if n == 0x180 and self.priv == 1 and self.TVM:
            bad = True
        if bad:
            raise Trap(2, insn)
        v = rs1 if f3 & 4 else self.x[rs1]
        if writes and n == 0x345:       # goes to mstatus, and takes the interrupt if any of the five bits is 1
            b = self.mnxti(v >> 16 & 0xff if f3 == 2 else self.mpil)
            low = v & 31
            self.write(0x300, self.status() | low if f3 & 3 == 2 else self.status() & ~low, f3, rs1)
            if b and low:
                self.mil, self.c_code, self.c_int, self.taken = b[1], b[0], 1, b[0]
                self.seen["mnxti takes"] += 1
            self.seen["mnxti empty" if not b else "mnxti hit"] += 1
        elif writes:
            base = old & ~0x200 | self.soft & 0x200 if n == 0x344 else old          # set and clear work on the writable SEIP, not on the line
            self.write(n, {1: v, 2: base | v, 3: base & ~v}[f3 & 3] & M32, f3, rs1)
        return old

    # ---- traps
    def take(self, cause, epc, tval, irq=None):
        """Trap entry; irq = (id, level, vectored)."""
        if self.priv != 3 and (self.mideleg if irq else self.medeleg) >> cause & 1:
            self.seen[("interrupt " if irq else "exception ") + str(cause) + " from " + "US-M"[self.priv] + " to S"] += 1
            self.sepc, self.stval, self.scause = epc & ~3, tval, int(irq is not None) << 31 | cause
            self.SPIE, self.SIE, self.SPP, self.priv, self.pc = self.SIE, 0, self.priv, 1, self.stvec
            return
        self.mepc, self.mtval = epc & ~3, tval
        self.c_int, self.c_code = int(irq is not None), cause & 31
        if self.clic:
            self.mpil, self.minhv = self.mil, int(self.table)
            if irq:
                self.seen[f"level {'raised' if self.priv == 3 and self.mil else 'entered'}"] += 1
                self.mil = irq[1]
            elif self.priv != 3:
                self.mil = 0
        self.seen[("interrupt " if irq else "exception ") + str(cause) + " from " + "US-M"[self.priv]] += 1
        self.MPIE, self.MIE, self.MPP, self.priv, self.table = self.MIE, 0, self.priv, 3, False
        self.pc = self.mtvec & ~63 if self.clic else self.mtvec & ~3
        if self.clic and irq and irq[2]:
            self.pc, self.table, self.taken = self.mtvt + 4 * irq[0], True, irq[0]
            self.seen["hardware vectored"] += 1

    # ---- one instruction; returns (rd, value, memory access)
    def execute(self, insn, ev):
        op, rd, f3, rs1, rs2, f7 = insn & 127, insn >> 7 & 31, insn >> 12 & 7, insn >> 15 & 31, insn >> 20 & 31, insn >> 25
        a, b, pc, npc, v, mem = self.x[rs1], self.x[rs2], self.pc, self.pc + 4, None, None
        i_imm, bad = sx(insn >> 20, 12), Trap(2, insn)
        if op == 0x37:
            v = insn & 0xfffff000
        elif op == 0x17:
            v = pc + (insn & 0xfffff000)
        elif op == 0x6f:
            v, npc = npc, pc + sx((insn >> 31) << 20 | (insn >> 12 & 255) << 12 | (insn >> 20 & 1) << 11 | (insn >> 21 & 1023) << 1, 21)
        elif op == 0x67 and f3 == 0:
            v, npc = npc, a + i_imm & ~1
        elif op == 0x63 and f3 not in (2, 3):
            t = (a == b, a != b, 0, 0, sx(a, 32) < sx(b, 32), sx(a, 32) >= sx(b, 32), a < b, a >= b)[f3]
            if t:
                npc = pc + sx((insn >> 31) << 12 | (insn >> 7 & 1) << 11 | (insn >> 25 & 63) << 5 | (insn >> 8 & 15) << 1, 13)
        elif op == 0x03 and f3 in (0, 1, 2, 4, 5):
            n, at = 1 << (f3 & 3), a + i_imm & M32
            pa = self.data(at, n, False, ev)
            word = int.from_bytes(self.ram[pa - 0x10000000 & ~3:][:4], "little") if pa is not None else ev["mdr"]
            v = word >> 8 * (at & 3) & (1 << 8 * n) - 1
            v = v if f3 & 4 else sx(v, 8 * n)
            mem = ("load", at, (1 << n) - 1 << (at & 3), word)
        elif op == 0x23 and f3 < 3:
            n, at = 1 << f3, a + sx(insn >> 25 << 5 | rd, 12) & M32
            pa = self.data(at, n, True, ev)
            if pa is not None:
                self.ram[pa - 0x10000000:pa - 0x10000000 + n] = (b & (1 << 8 * n) - 1).to_bytes(n, "little")
            mem, rd = ("store", at, (1 << n) - 1 << (at & 3), (b & (1 << 8 * n) - 1) << 8 * (at & 3)), 0
        elif op == 0x13 and (f3 not in (1, 5) or f7 == 0 or (f3 == 5 and f7 == 0x20)):
            c, n = i_imm & M32, rs2
            v = (a + c, a << n, sx(a, 32) < sx(c, 32), a < c, a ^ c, sx(a, 32) >> n if f7 == 0x20 else a >> n, a | c, a & c)[f3]
        elif op == 0x33 and f7 == 1:
            sa, sb = sx(a, 32), sx(b, 32)
            if f3 < 4:
                v = (sa * sb, sa * sb >> 32, sa * b >> 32, a * b >> 32)[f3]
            elif b == 0:
                v = -1 if f3 < 6 else a
            else:
                p, q = (a, b) if f3 & 1 else (sa, sb)
                quo = abs(p) // abs(q) * (1 if (p < 0) == (q < 0) else -1)
                v = quo if f3 < 6 else p - quo * q
        elif op == 0x33 and (f7 == 0 or (f7 == 0x20 and f3 in (0, 5))):
            n = b & 31
            v = (a - b if f7 else a + b, a << n, sx(a, 32) < sx(b, 32), a < b, a ^ b, sx(a, 32) >> n if f7 else a >> n, a | b, a & b)[f3]
        elif op == 0x0b and (f7 == 1 or (f7 == 0 and f3 < 4)):
            v = dsp.execute(DSP[f3 + 4 * f7], a, b, self.x[rd])
        elif op == 0x0f and f3 == 0:
            rd = 0
        elif op == 0x73 and f3 & 3:
            v = self.csr(insn)
        elif insn == 0x73:
            raise Trap(8 + self.priv, 0)
        elif insn == 0x100073:
            raise Trap(3, pc)
        elif insn == 0x30200073 and self.priv == 3:
            npc = self.leave()
        elif insn == 0x10500073 and (self.priv == 3 or not self.TW) and not (self.s_en and self.priv == 0):
            pass
        elif insn == 0x10200073 and self.s_en and (self.priv == 3 or (self.priv == 1 and not self.TSR)):
            npc, self.priv, self.SIE, self.SPIE, self.SPP, self.MPRV = self.sepc, self.SPP, self.SPIE, 1, 0, 0
            self.seen["sret to " + "US"[self.priv]] += 1
        elif insn & 0xfe007fff == 0x12000073 and self.s_en and (self.priv == 3 or (self.priv == 1 and not self.TVM)):
            rd = 0
            self.seen["sfence.vma"] += 1
        else:
            raise bad
        npc &= M32
        if npc & 3 and op in (0x63, 0x67, 0x6f):
            raise Trap(0, npc)
        if v is not None and rd:
            self.x[rd] = v & M32
        else:
            rd = 0
        self.pc = npc
        return rd, self.x[rd], mem

    def leave(self):
        """mret"""
        self.priv, self.MIE, self.MPIE, self.MPP = self.MPP, self.MPIE, 1, 0
        if self.priv != 3:
            self.MPRV = 0
        if self.clic:
            self.mil = self.mpil
            if self.priv != 3:
                self.th = 0
            self.table = bool(self.minhv)
            self.seen["mret reads the table"] += self.table
        return self.mepc

    # ---- lock step
    def snapshot(self):
        s = [self.priv, self.status(), self.mepc, self.cause(), self.mtval, self.mtvec, self.mie, self.mscratch]
        if self.c:
            s += [self.mil << 24 | self.mpil << 16 | self.th << 8 | self.clic << 1 | self.clic_en, self.c.ip(), self.c.ie, self.mtvt | self.minhv, self.sel]
        if self.smode:
            s += [self.medeleg << 16 | self.mideleg | self.s_en, self.sepc, self.scause, self.stval, self.stvec, self.sscratch, self.satp,
                  self.scounteren << 16 | self.sfiom << 13 | self.mfiom << 12 | self.soft]
        return s


SNAMES = ["medeleg/mideleg/S_EN", "sepc", "scause", "stval", "stvec", "sscratch", "satp", "scounteren/fiom/mip"]
NAMES = ["priv", "mstatus", "mepc", "mcause", "mtval", "mtvec", "mie", "mscratch", "levels", "clicintip", "clicintie", "mtvt/minhv", "miselect"]
HALT = {2: 1, 0: 2, 1: 3, 4: 4, 6: 5, 5: 6, 7: 7, 8: 8, 9: 8, 11: 8, 3: 9, 12: 11, 13: 12, 15: 13}


def check(hart, trace):
    """Raises Mismatch at the first difference; returns the number of events."""
    count, last = 0, ""

    def need(ok, *what):
        if not ok:
            raise Mismatch(f"event {count}: {' '.join(map(str, what))} | {last} | model pc={hart.pc:x} priv={hart.priv}")

    def quiet(first, end):
        for k in range(first, min(end, hart.now)):
            present, hart.lines = hart.lines, next(v for c, v in reversed(hart.history) if c <= k)
            need(hart.interrupt() is None, "interrupt not taken in cycle", k, hart.interrupt())
            hart.lines = present
        for k in range(max(first, hart.now), end):
            hart.advance(k)
            need(hart.interrupt() is None, "interrupt not taken in cycle", k, hart.interrupt())
    for line in trace:
        last, f = line.strip(), line.split()
        kind = f[0]
        if kind == "S":
            at, v = int(f[1]), int(f[2], 16)
            assert at >= hart.now, "line change in the past"
            if at == hart.now:
                hart.lines = v
                hart.history.append((at, v))
            else:
                hart.changes.append((at, v))
            continue
        count += 1
        if kind == "C":
            want, got = hart.snapshot(), [int(v, 16) for v in f[1:]]
            if want != got[:len(want)]:
                need(False, "state after", {n: (hex(a), hex(b)) for n, a, b in zip(NAMES[:8] + SNAMES if hart.smode else NAMES, want, got) if a != b}, "(model, core)")
            continue
        cyc = int(f[1])
        if kind == "Q":                     # the core looked for interrupts in these cycles, then translated the address of the instruction
            count -= 1
            quiet(cyc, int(f[2]) + 1)
            continue
        if kind == "L":                     # the program is longer than the cycle limit: checked up to here
            hart.seen["cut off"] += 1
            return count
        if kind == "W":                     # silent for 3000 cycles: right only in a wfi that nothing ends
            need(hart.fetch(hart.pc) == 0x10500073, "the core hangs")
            for k in range(max(hart.now, cyc - 2900), cyc):
                hart.advance(k)
                need(hart.wake() is None, "the core hangs in wfi")
            hart.seen["ends waiting"] += 1
            return count
        if kind == "V":
            hart.advance(cyc)
            need(hart.table and int(f[2], 16) == hart.pc, "table read")
            word = hart.fetch(hart.pc)
            need(int(f[3], 16) == word, "table word")
            hart.pc, hart.table = word & ~1, False
            hart.edge()
            continue
        if kind == "H":
            try:
                hart.execute(hart.fetch(hart.pc), {"mdr": 0})
            except Trap as t:
                need(hart.halt_mode and HALT[t.cause] == int(f[2], 16), "halt cause")
                return count
            need(False, "the model does not halt")
        d0, d1 = int(f[2]), int(f[3])
        if kind == "I":
            quiet(d0, d1)
            hart.advance(d1)
            b = hart.interrupt()
            need(b is not None and d1 == cyc, "interrupt without a reason")
            need((int(f[4], 16), int(f[5], 16)) == (hart.pc, 1 << 31 | b[0]), "interrupt", b)
            hart.take(b[0], hart.pc, 0, b)
            hart.edge()
            continue
        w0, pc = int(f[4]), int(f[5], 16)
        v = [int(x, 16) for x in f[6:]]
        if d0 >= 0:
            quiet(d0, d1 + 1)
        need(pc == hart.pc, "pc")
        if kind == "R" and v[0] == 0x10500073:
            for k in range(w0, cyc):
                hart.advance(k)
                need(hart.wake() is None, "wfi should have ended in cycle", k)
            hart.advance(cyc)
            need(hart.wake() is not None, "wfi ended without a reason")
        hart.advance(cyc)
        cycle_view, hart.wrote_cycle, hart.wrote_instret = hart.cyc_seen, None, False
        try:
            insn = hart.fetch(pc)
            need(insn == v[0] or kind == "X", "instruction", hex(insn))
            rd, value, mem = hart.execute(insn, {"mdr": v[7] if kind == "R" else 0})
        except Trap as t:
            need(kind == "X" and (t.cause, t.tval) == (v[1], v[2]), "exception", t.cause, hex(t.tval))
            hart.take(t.cause, pc, t.tval)
            hart.cyc_seen = None
            hart.edge()
            continue
        need(kind == "R", "no exception expected")
        need((rd, value if rd else 0) == (v[1], v[2]), "result", rd, hex(value))
        if mem:
            if mem[0] == "load":
                need((mem[1], mem[2]) == (v[3], v[4]) and mem[3] == v[7], "load", hex(mem[1]), mem[2], hex(mem[3]))
            else:
                m = sum(255 << 8 * i for i in range(4) if mem[2] >> i & 1)
                need((mem[1], mem[2], mem[3]) == (v[3], v[5], v[6] & m), "store", hex(mem[1]), mem[2], hex(mem[3]))
        else:
            need(v[4] == v[5] == 0, "no memory access expected")
        hart.cyc_seen = hart.wrote_cycle
        if not hart.wrote_instret:
            hart.instret = hart.instret + 1 & (1 << 64) - 1
        hart.edge()
    raise Mismatch("trace ends without a halt")
