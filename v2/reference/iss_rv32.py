"""Independent RV32I + Zmmul instruction-set simulator (G3 ISA oracle; Spike build was not permitted in this session).

Written from the RISC-V unprivileged spec, not from the Fault-V RTL. Scope: RV32I base integer ISA (no CSR/FENCE.I/
privileged), Zmmul (MUL, MULH, MULHSU, MULHU). Memory map mirrors the Fault-V SoC: IMEM [0, 0x4000) fetch-only,
DMEM [0x1000_0000, +16 KiB) data. EBREAK/ECALL/any trap stops the run (Fault-V halts; documented difference from a
privileged core). Commit trace: (pc, insn, rd, value) for every retired instruction that writes rd != 0 also logs
rd/value; stores log (addr, data, mask).
"""
M32 = 0xFFFFFFFF


def sx(v, bits):
    v &= (1 << bits) - 1
    return v - (1 << bits) if v >> (bits - 1) else v


class Halt(Exception):
    pass


class ISS:
    IMEM, DMEM, DMEM_SIZE = 0x0, 0x10000000, 0x4000

    def __init__(self, imem_words, dmem_words=None):
        self.imem = list(imem_words)
        self.dmem = bytearray(self.DMEM_SIZE)
        for i, w in enumerate(dmem_words or []):
            self.dmem[4 * i:4 * i + 4] = (w & M32).to_bytes(4, "little")
        self.x = [0] * 32
        self.pc = 0
        self.trace = []
        self.halt_cause = None

    def rd_mem(self, a, n, signed):
        if not (self.DMEM <= a and a + n <= self.DMEM + self.DMEM_SIZE) or a % n:
            raise Halt("load_fault")
        v = int.from_bytes(self.dmem[a - self.DMEM:a - self.DMEM + n], "little")
        return sx(v, 8 * n) & M32 if signed else v

    def wr_mem(self, a, n, v):
        if not (self.DMEM <= a and a + n <= self.DMEM + self.DMEM_SIZE) or a % n:
            raise Halt("store_fault")
        self.dmem[a - self.DMEM:a - self.DMEM + n] = (v & ((1 << 8 * n) - 1)).to_bytes(n, "little")

    def step(self):
        pc = self.pc
        if pc % 4 or not (0 <= pc < 4 * len(self.imem)):
            raise Halt("fetch_fault")
        ins = self.imem[pc // 4]
        op, rd, f3, rs1, rs2, f7 = ins & 0x7F, (ins >> 7) & 31, (ins >> 12) & 7, (ins >> 15) & 31, (ins >> 20) & 31, ins >> 25
        a, b = self.x[rs1], self.x[rs2]
        imm_i = sx(ins >> 20, 12)
        imm_s = sx(((ins >> 25) << 5) | ((ins >> 7) & 31), 12)
        imm_b = sx(((ins >> 31) << 12) | (((ins >> 7) & 1) << 11) | (((ins >> 25) & 63) << 5) | (((ins >> 8) & 15) << 1), 13)
        imm_u = ins & 0xFFFFF000
        imm_j = sx(((ins >> 31) << 20) | (((ins >> 12) & 255) << 12) | (((ins >> 20) & 1) << 11) | (((ins >> 21) & 1023) << 1), 21)
        npc, wb, store = pc + 4, None, None
        if op == 0x37:
            wb = imm_u
        elif op == 0x17:
            wb = (pc + imm_u) & M32
        elif op == 0x6F:
            wb, npc = pc + 4, (pc + imm_j) & M32
        elif op == 0x67 and f3 == 0:
            wb, npc = pc + 4, (a + imm_i) & ~1 & M32
        elif op == 0x63:
            sa, sb = sx(a, 32), sx(b, 32)
            take = {0: a == b, 1: a != b, 4: sa < sb, 5: sa >= sb, 6: a < b, 7: a >= b}.get(f3)
            if take is None:
                raise Halt("illegal")
            if take:
                npc = (pc + imm_b) & M32
        elif op == 0x03:
            addr = (a + imm_i) & M32
            n, sg = {0: (1, True), 1: (2, True), 2: (4, True), 4: (1, False), 5: (2, False)}.get(f3, (None, None))
            if n is None:
                raise Halt("illegal")
            wb = self.rd_mem(addr, n, sg)
        elif op == 0x23:
            addr = (a + imm_s) & M32
            n = {0: 1, 1: 2, 2: 4}.get(f3)
            if n is None:
                raise Halt("illegal")
            self.wr_mem(addr, n, b)
            store = (addr, b & ((1 << 8 * n) - 1), n)
        elif op == 0x13:
            sh = (ins >> 20) & 31
            if f3 == 0:
                wb = (a + imm_i) & M32
            elif f3 == 2:
                wb = int(sx(a, 32) < imm_i)
            elif f3 == 3:
                wb = int(a < (imm_i & M32))
            elif f3 == 4:
                wb = (a ^ imm_i) & M32
            elif f3 == 6:
                wb = (a | imm_i) & M32
            elif f3 == 7:
                wb = (a & imm_i) & M32
            elif f3 == 1 and f7 == 0:
                wb = (a << sh) & M32
            elif f3 == 5 and f7 == 0:
                wb = a >> sh
            elif f3 == 5 and f7 == 0x20:
                wb = (sx(a, 32) >> sh) & M32
            else:
                raise Halt("illegal")
        elif op == 0x33:
            if f7 == 1:      # Zmmul
                if f3 == 0:
                    wb = (a * b) & M32
                elif f3 == 1:
                    wb = ((sx(a, 32) * sx(b, 32)) >> 32) & M32
                elif f3 == 2:
                    wb = ((sx(a, 32) * b) >> 32) & M32
                elif f3 == 3:
                    wb = ((a * b) >> 32) & M32
                else:
                    raise Halt("illegal")   # DIV/REM not in Zmmul
            else:
                k = (f7, f3)
                ops = {(0, 0): a + b, (0x20, 0): a - b, (0, 1): a << (b & 31), (0, 2): int(sx(a, 32) < sx(b, 32)),
                       (0, 3): int(a < b), (0, 4): a ^ b, (0, 5): a >> (b & 31), (0x20, 5): sx(a, 32) >> (b & 31),
                       (0, 6): a | b, (0, 7): a & b}
                if k not in ops:
                    raise Halt("illegal")
                wb = ops[k] & M32
        elif op == 0x73 and ins in (0x00100073, 0x00000073):
            self.trace.append((pc, ins, 0, 0, None))
            raise Halt("ebreak" if ins == 0x00100073 else "ecall")
        else:
            raise Halt("illegal")
        if wb is not None and rd:
            self.x[rd] = wb & M32
        self.trace.append((pc, ins, rd if (wb is not None and rd) else 0, (wb & M32) if (wb is not None and rd) else 0, store))
        self.pc = npc

    def run(self, max_steps=200000):
        try:
            for _ in range(max_steps):
                self.step()
            self.halt_cause = "step_limit"
        except Halt as h:
            self.halt_cause = str(h)
        return self
