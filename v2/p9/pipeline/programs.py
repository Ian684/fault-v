"""Random programs for the pipelined core: those of H2T with more of what a pipeline can get wrong. In every second program only four
registers are in use, so that neighbours depend on each other."""
from progs import Program


class Dense(Program):
    def __init__(self, rng, features=()):
        super().__init__(rng, features)
        self.few = rng.choice([None, [0, 5, 6, 7]])

    def reg(self):
        return self.r.choice(self.few) if self.few else super().reg()

    def long(self, rd, x, y):
        """An instruction that takes several cycles in X."""
        a, r = self.a, self.r
        if r.random() < 0.5:
            a.divu(rd, x, y)
        else:
            a.custom(r.choice([0, 3, 11]), rd, x, y)

    def behind(self):
        """A long instruction right behind a load or store that traps."""
        a, r = self.a, self.r
        a.lw(self.reg(), r.choice([1, 0x100]), r.choice([27, 27, 28]))
        for _ in range(r.randrange(1, 3)):
            self.long(self.reg(), self.reg(), self.reg())

    def odd_branch(self):
        """A conditional branch to a target that is not a multiple of four: an exception only if it is taken."""
        r = self.r
        for _ in range(r.randrange(1, 4)):
            self.a.word(0x163 | r.choice([0, 0xfe000080]) | r.choice([0, 1, 4, 5, 6, 7]) << 12 | self.reg() << 15 | self.reg() << 20)

    def wall(self):
        """U-mode walks from a load into a word that it must not execute."""
        a, r = self.a, self.r
        word = self.new()
        a.li(30, word)
        a.srli(30, 30, 2)
        a.csrrw(0, 0x3b0, 30)
        a.addi(30, 0, 0x10)
        a.csrrw(0, 0x3a0, 30)
        self.leave()
        for _ in range(r.randrange(3)):
            a.lw(self.reg(), 4 * r.randrange(64), 28)
        a.label(word)
        r.choice([a.ecall, a.ebreak, self.csr, self.alu, self.memory, lambda: a.csrrs(self.reg(), 0xc00, 0)])()

    def blocks(self):
        return super().blocks() + [(self.behind, 2), (self.odd_branch, 1), (self.wall, 1)]

    def handlers(self):
        super().handlers()
        self.a.label("long entry")
        self.long(19, 28, 27)
        self.a.j("trap")

    def start(self):
        super().start()
        if self.r.random() < 0.5:
            self.a.li(30, "long entry")
            self.a.csrrw(0, 0x305, 30)


VARIANTS = {name: (Dense, {}, 0x888) for name in ("pipeline", "pipeline:depth8")}
