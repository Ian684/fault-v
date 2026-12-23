"""Small RV32 assembler for test programs: a = Asm(); a.label("loop"); a.addi(5, 5, -1); a.bne(5, 0, "loop"); words = a.words()"""
M32 = 0xffffffff
OPS = dict(add=(0, 0), sub=(0x20, 0), sll=(0, 1), slt=(0, 2), sltu=(0, 3), xor=(0, 4), srl=(0, 5), sra=(0x20, 5), or_=(0, 6), and_=(0, 7),
           mul=(1, 0), mulh=(1, 1), mulhsu=(1, 2), mulhu=(1, 3), div=(1, 4), divu=(1, 5), rem=(1, 6), remu=(1, 7))
OPI = dict(addi=0, slti=2, sltiu=3, xori=4, ori=6, andi=7)
LOADS, STORES = dict(lb=0, lh=1, lw=2, lbu=4, lhu=5), dict(sb=0, sh=1, sw=2)
BRANCHES = dict(beq=0, bne=1, blt=4, bge=5, bltu=6, bgeu=7)
CSRS = dict(csrrw=1, csrrs=2, csrrc=3, csrrwi=5, csrrsi=6, csrrci=7)
FIXED = dict(ecall=0x73, ebreak=0x100073, mret=0x30200073, sret=0x10200073, wfi=0x10500073, fence=0x0ff0000f, dret=0x7b200073)


class Asm:
    def __init__(self, base=0):
        self.base, self.code, self.labels = base, [], {}

    @property
    def here(self):
        return self.base + 4 * len(self.code)

    def label(self, name):
        assert name not in self.labels, name
        self.labels[name] = self.here

    def org(self, address, fill=0x13):
        n = (address - self.here) // 4
        assert n >= 0, (hex(address), hex(self.here))
        self.code += [fill] * n

    def word(self, *w):
        self.code += [x if isinstance(x, tuple) else x & M32 for x in w]

    def address(self, name, offset=0):
        self.code.append(("w", name, offset))

    def align(self, n):
        self.org((self.here + n - 1) // n * n)

    def li(self, rd, v):
        """Always two instructions; v may be a label."""
        self.code += [("hi", rd, v), ("lo", rd, v)]

    def jal(self, rd, target):
        self.code.append(("j", rd, target, self.here))

    def j(self, target):
        self.jal(0, target)

    def jalr(self, rd, rs, imm=0):
        self.word((imm & 0xfff) << 20 | rs << 15 | rd << 7 | 0x67)

    def lui(self, rd, v):
        self.word(v & 0xfffff000 | rd << 7 | 0x37)

    def auipc(self, rd, v):
        self.word(v & 0xfffff000 | rd << 7 | 0x17)

    def custom(self, n, rd, a, b):
        self.word((n >= 4) << 25 | b << 20 | a << 15 | (n if n < 4 else n - 4) << 12 | rd << 7 | 0x0b)

    def sfence(self, rs1=0, rs2=0):
        self.word(9 << 25 | rs2 << 20 | rs1 << 15 | 0x73)

    def __getattr__(self, name):
        if name in OPS:
            f7, f3 = OPS[name]
            return lambda rd, a, b: self.word(f7 << 25 | b << 20 | a << 15 | f3 << 12 | rd << 7 | 0x33)
        if name in OPI:
            return lambda rd, a, imm: self.word((imm & 0xfff) << 20 | a << 15 | OPI[name] << 12 | rd << 7 | 0x13)
        if name in ("slli", "srli", "srai"):
            return lambda rd, a, n: self.word((name == "srai") << 30 | n << 20 | a << 15 | (1 if name == "slli" else 5) << 12 | rd << 7 | 0x13)
        if name in LOADS:
            return lambda rd, imm, a: self.word((imm & 0xfff) << 20 | a << 15 | LOADS[name] << 12 | rd << 7 | 0x03)
        if name in STORES:
            return lambda b, imm, a: self.word((imm >> 5 & 0x7f) << 25 | b << 20 | a << 15 | STORES[name] << 12 | (imm & 31) << 7 | 0x23)
        if name in BRANCHES:
            return lambda a, b, target: self.code.append(("b", BRANCHES[name], a, b, target, self.here))
        if name in CSRS:
            return lambda rd, csr, rs: self.word(csr << 20 | rs << 15 | CSRS[name] << 12 | rd << 7 | 0x73)
        if name in FIXED:
            return lambda: self.word(FIXED[name])
        raise AttributeError(name)

    def words(self):
        def at(x):
            return self.labels[x] if isinstance(x, str) else x
        out = []
        for w in self.code:
            if isinstance(w, int):
                out.append(w)
            elif w[0] == "w":
                out.append(at(w[1]) + w[2])
            elif w[0] in ("hi", "lo"):
                v = at(w[2]) & M32
                out.append((v + 0x800 & 0xfffff000) | w[1] << 7 | 0x37 if w[0] == "hi" else (v & 0xfff) << 20 | w[1] << 15 | w[1] << 7 | 0x13)
            elif w[0] == "j":
                o = at(w[2]) - w[3]
                assert -1 << 20 <= o < 1 << 20
                out.append((o >> 20 & 1) << 31 | (o >> 1 & 0x3ff) << 21 | (o >> 11 & 1) << 20 | (o >> 12 & 0xff) << 12 | w[1] << 7 | 0x6f)
            else:
                o = at(w[4]) - w[5]
                assert -4096 <= o < 4096, w
                out.append((o >> 12 & 1) << 31 | (o >> 5 & 0x3f) << 25 | w[3] << 20 | w[2] << 15 | w[1] << 12 | (o >> 1 & 15) << 8 | (o >> 11 & 1) << 7 | 0x63)
        return out


def image(path, code, data=()):
    with open(path, "w") as f:
        f.write(f"{len(code)} {len(data)}\n" + "".join(f"{w:x}\n" for w in [*code, *data]))
