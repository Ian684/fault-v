"""H2T-2 directed tests (divide, U-mode, PMP), spec h2t_arch v0.3.3 §3-§5, §7.
From repo root: ../venv/Scripts/python.exe -B v2/verify/h2t/core2.py
Same bench and trace format as core.py (tb_core.sv); trace columns:
0 order, 1 pc, 2 insn, 3 priv, 4 rd, 5 rd value, 6 mem addr, 7 rmask, 8 wmask, 9 rdata, 10 wdata,
11 trap, 12 cause, 13 epc, 14 tval, 15 irq, 16 irq cause, 17 halt_mode, 18 CSR writes.
"""
import json
import re
import sys
import unittest

from run import HERE, receipt
from suites import build, viv
from core import csr, wr, load, store, li, i_type, s_type, j_type, EBREAK, ON, OFF, MRET, WFI, NOP, MASK
from isa_diff import r_type, b_type

M32 = 0xffffffff
INT_MIN = 0x80000000


def s32(x):
    x &= M32
    return x - (1 << 32) if x >> 31 else x


def ref_div(op, a, b):
    """RISC-V M semantics. op = funct3 & 3: 0 div, 1 divu, 2 rem, 3 remu."""
    a &= M32
    b &= M32
    if op in (0, 2):
        sa, sb = s32(a), s32(b)
        if sb == 0:
            return M32 if op == 0 else a
        if sa == -(1 << 31) and sb == -1:
            return INT_MIN if op == 0 else 0
        q = abs(sa) // abs(sb)
        if (sa < 0) != (sb < 0):
            q = -q
        return (q if op == 0 else sa - q * sb) & M32
    if b == 0:
        return M32 if op == 1 else a
    return (a // b if op == 1 else a % b) & M32


def div(op, rd=10, rs1=1, rs2=2):
    return r_type(1, rs2, rs1, 4 + op, rd)


def ld(rd=11, base=1):
    return i_type(0, base, 2, rd, 3)


def addi(rd, rs, imm):
    return i_type(imm, rs, 0, rd, 0x13)


# Layout: setup code at 0x000 (<= 64 words), user code at 0x100 (<= 64 words), trap handler at 0x200.
USER = 0x100
SETUP = li(3, 0x200) + [wr(0x305, 3), OFF]
# Trap handler: an ecall (from U or M) ends the test (halt mode on, ebreak); any other trap skips the trapping
# instruction (mepc += 4) and returns to the mode in MPP.
# 0 csrr x5,mcause; 1-2 ecall from U -> tail; 3-4 ecall from M -> tail; 5-8 mepc += 4, mret; 9-10 tail.
HANDLER = [csr(0x342, rd=5), addi(6, 5, -8), b_type(28, 0, 6, 0), addi(6, 5, -11), b_type(20, 0, 6, 0),
           csr(0x341, rd=4), addi(4, 4, 4), wr(0x341, 4), MRET, ON, EBREAK]
ECALL = 0x73
TO_USER = li(1, USER) + [wr(0x341, 1)] + li(1, 0x1800) + [csr(0x300, 3, 1, 0), MRET]   # mepc, MPP <- U, mret


def image(setup, user=(), handler=HANDLER):
    setup = list(setup)
    user = list(user)
    assert len(setup) <= 64 and len(user) <= 64, (len(setup), len(user))
    return setup + [NOP] * (64 - len(setup)) + user + [NOP] * (64 - len(user)) + list(handler)


def pmp(entry, cfg, addr):
    """Write pmpaddr[entry] then OR cfg into its pmpcfg byte (other bytes of that register keep their value)."""
    return li(1, addr) + [wr(0x3b0 + entry)] + li(1, cfg << (8 * (entry % 4))) + [csr(0x3a0 + entry // 4, 2, 1, 0)]


R, W, X, L = 1, 2, 4, 0x80
TOR, NA4, NAPOT = 0x08, 0x10, 0x18
# Entry 15: the whole address space RWX (NAPOT, pmpaddr all ones) so U-mode code runs unless a lower entry denies it.
ALL = pmp(15, NAPOT | R | W | X, M32)

images = {}

# --- Divide -------------------------------------------------------------------------------------------------------
div_cases = [(7, 2), (-7, 2), (7, -2), (-7, -2), (5, 0), (-5, 0), (0, 0), (INT_MIN, -1), (INT_MIN, 1), (M32, 1),
             (1, M32), (INT_MIN, INT_MIN), (0x7fffffff, 3), (123456789, -1000), (-1, M32), (0x12345678, 0x9abc)]
div_code, div_expect = [], []
for a, b in div_cases:
    for op in range(4):
        div_code += li(1, a) + li(2, b) + [div(op)]
        div_expect.append(ref_div(op, a, b))
images['div'] = div_code + [EBREAK]
# Interrupt while a divide runs: it completes, the trap is taken right after (mepc = div + 4).
images['irq_div'] = image(SETUP + [csr(0x300, 6, 8, 0)] + li(1, 0x02004000) + li(2, 1024) + [store()] +
                          li(2, 128) + [wr(0x304, 2)] + li(1, 0x0200bff8) + li(2, 1022) + li(3, -7) + li(4, 3) +
                          [store(), div(0, 10, 3, 4), ECALL],
                          handler=[wr(0x304, 0), csr(0x342, rd=11), ON, EBREAK])

# --- U-mode -------------------------------------------------------------------------------------------------------
images['u_ecall'] = image(SETUP + ALL + TO_USER, [addi(10, 0, 5), ECALL])
images['u_illegal'] = image(SETUP + ALL + TO_USER,
                            [csr(0x300), csr(0x7c0), wr(0x340, 0), MRET, csr(0xb00), addi(10, 0, 7), ECALL])
# mcounteren = CY | IR: cycle/instret(h) readable, time and hpmcounter3 illegal.
images['u_counters'] = image(SETUP + ALL + li(1, 5) + [wr(0x306)] + TO_USER,
                             [csr(0xc00), csr(0xc01), csr(0xc02), csr(0xc80), csr(0xc81), csr(0xc82), csr(0xc03),
                              ECALL])
# wfi in U: illegal with TW = 1; with TW = 0 it waits for (mip & mie) != 0 and the interrupt is taken in U although
# mstatus.MIE = 0.
images['u_wfi_tw'] = image(SETUP + ALL + li(1, 1 << 21) + [csr(0x300, 2, 1, 0)] + TO_USER, [WFI, ECALL])
images['u_wfi'] = image(SETUP + ALL + li(1, 0x02004000) + li(2, 600) + [store()] + li(2, 128) + [wr(0x304, 2)] +
                        TO_USER, [WFI, ECALL],
                        handler=[wr(0x304, 0), csr(0x342, rd=11), csr(0x300, rd=12), csr(0x341, rd=4), wr(0x341, 4)] +
                        [ON, EBREAK])
# custom-0 (Fault-V accelerator ops) are legal in U-mode (spec §8).
CUSTOM = [((n >= 4) << 25) | ((n if n < 4 else n - 4) << 12) | 0x50b for n in range(12)]
images['u_custom'] = image(SETUP + ALL + TO_USER, [CUSTOM[0], CUSTOM[8], ECALL])
# MPP WARL: writing 01 or 10 keeps the old value; mret to U clears MPRV.
images['mpp_warl'] = image(SETUP + [csr(0x300)] + li(1, 0x1800) + [csr(0x300, 3, 1, 0)] + li(1, 0x0800) +
                           [csr(0x300, 2, 1, 0), csr(0x300)] + li(1, 0x1800) + [csr(0x300, 3, 1, 0)] +
                           li(1, 0x1000) + [csr(0x300, 2, 1, 0), csr(0x300)] + li(1, 1 << 17) +
                           [csr(0x300, 2, 1, 0)] + ALL + TO_USER,
                           [ECALL], handler=[csr(0x300, rd=10), ON, EBREAK])
# MPRV: M-mode loads/stores checked as U when MPP = U. No PMP entry: U would fail, so the M-mode load faults.
images['mprv'] = image(SETUP + li(1, 0x1800) + [csr(0x300, 3, 1, 0)] + li(1, 1 << 17) + [csr(0x300, 2, 1, 0)] +
                       li(1, 0x10000000) + [load(), addi(10, 0, 9)] + li(1, 0x1800) + [csr(0x300, 2, 1, 0)] +
                       li(1, 0x10000000) + [ld(), ECALL])

# --- PMP ----------------------------------------------------------------------------------------------------------
# TOR: entry 0 [0, 0x4000) X (IMEM; the SoC has no data path to it), entry 1 [0x4000, 0x10001000) R (first 4 KiB of
# DMEM read-only), entry 2 [0x10001000, 0x10004000) R+W. MMIO above has no entry: U fails.
tor = pmp(0, TOR | X, 0x4000 >> 2) + pmp(1, TOR | R, 0x10001000 >> 2) + pmp(2, TOR | R | W, 0x10004000 >> 2)
images['pmp_tor'] = image(SETUP + tor + TO_USER,
                          li(1, USER) + [store()] +                              # U store to IMEM: denied
                          li(1, 0x10000000) + [ld(), store()] + li(1, 0x10002000) + [store(), ld()] +
                          li(1, 0x20000000) + [ld(), store(), ECALL])
# Entry 0 NAPOT 4 KiB of DMEM read-only; entry 1 NA4 word 0x10002000 RW; entry 2 NAPOT IMEM X for the user code.
napot = (pmp(0, NAPOT | R, (0x10000000 >> 2) | ((0x1000 >> 3) - 1)) + pmp(1, NA4 | R | W, 0x10002000 >> 2) +
         pmp(2, NAPOT | X, (0 >> 2) | ((0x4000 >> 3) - 1)))
images['pmp_napot'] = image(SETUP + napot + TO_USER,
                            li(1, 0x10000ffc) + [load()] + li(1, 0x10001000) + [load()] + li(1, 0x10000010) +
                            [store()] + li(1, 0x10002000) + [store(), load()] + li(1, 0x10002004) + [store(), ECALL])
# Priority: entry 0 NA4 at 0x10000020 with no permission; entry 1 NAPOT 64 B around it RW. Lowest entry wins.
prio = (pmp(0, NA4, 0x10000020 >> 2) + pmp(1, NAPOT | R | W, (0x10000000 >> 2) | ((64 >> 3) - 1)) +
        pmp(2, NAPOT | X, (0x4000 >> 3) - 1))
images['pmp_prio'] = image(SETUP + prio + TO_USER, li(1, 0x10000020) + [store()] + li(1, 0x10000024) +
                           [store(), ECALL])
# Fetch: user code page without X -> instruction access fault at the first user fetch (tval = pc). The handler
# skips it (mepc + 4) and the next fetch faults again, so the handler stops after the first fault (test ends via ON).
images['pmp_fetch'] = image(SETUP + pmp(0, NAPOT | R | W, (0 >> 2) | ((0x4000 >> 3) - 1)) + TO_USER, [NOP, ECALL],
                            handler=[csr(0x342, rd=10), csr(0x343, rd=11), ON, EBREAK])
# Locks: entry 0 locked, R only over DMEM 4 KiB -> an M-mode store there faults, an M-mode load passes; writes to the
# locked cfg byte and pmpaddr0 are ignored; entry 2 locked TOR protects pmpaddr1. R = 0, W = 1 stores W = 0.
# Entry 2 (TOR [0, 0x10008000), RWX, locked) keeps M-mode fetch working below the locked R-only DMEM entry 0.
lock = (pmp(0, NAPOT | R | L, (0x10000000 >> 2) | ((0x1000 >> 3) - 1)) + pmp(2, TOR | R | W | X | L, 0x10008000 >> 2))
images['pmp_lock'] = image(SETUP + lock + li(1, 0x10000000) + [ld(), store()] +
                           li(1, 0x12345) + [wr(0x3b0), csr(0x3b0)] + [wr(0x3b1), csr(0x3b1)] +
                           li(1, 0xffff) + [csr(0x3a0, 1, 1, 10)] + [csr(0x3a0)] +
                           li(1, 0x02 << 24 | 0x7f << 8) + [wr(0x3a1), csr(0x3a1), ECALL])


def numbers(name, key):
    return [int(x) for x in re.findall('^' + key + r' (\d+)', logs[name], re.M)]


def rows_of(name):
    return rows[name]


def values(name):
    return [r[5] for r in rows[name] if r[4] == 10 and not r[11]]


def traps(name):
    # Excludes the halt-mode ebreak that ends every image.
    return [(r[12], r[13], r[14], r[3]) for r in rows[name] if r[11] and not r[17]]


def irqs(name):
    return [(r[16], r[13], r[3]) for r in rows[name] if r[15]]


class Stage2(unittest.TestCase):
    def test_div_values(self):
        got = [r[5] for r in rows['div'] if r[4] == 10 and (r[2] & 0xfe00707f) in (0x02004033, 0x02005033,
                                                                                    0x02006033, 0x02007033)]
        self.assertEqual(got, div_expect)

    def test_div_latency(self):
        ticks = [int(t) for t in re.findall(r'^EVENT \d+ (\d+)', logs['div'], re.M)]
        d = [b - a for a, b, r in zip(ticks, ticks[1:], rows['div'][1:]) if (r[2] & 0xfe00007f) == 0x02000033]
        print('div instruction cycles (retire to retire)', min(d), max(d))
        self.assertLessEqual(max(d), 34)
        DIV['max'] = max(d)
        DIV['min'] = min(d)

    def test_irq_div(self):
        i = next(i for i, r in enumerate(rows['irq_div']) if r[15])
        prev = rows['irq_div'][i - 1]
        self.assertEqual(prev[2], div(0, 10, 3, 4))
        self.assertEqual(prev[5], ref_div(0, -7, 3))
        self.assertEqual(rows['irq_div'][i][13], prev[1] + 4)
        self.assertEqual(rows['irq_div'][i][16], 0x80000007)
        pending = numbers('irq_div', 'PENDING')[0]
        entry = int(re.search(f'^EVENT {i} (\\d+)', logs['irq_div'], re.M)[1])
        print('irq during div: MTIP at', pending, 'entry at', entry, 'latency', entry - pending)
        self.assertLessEqual(entry - pending, 34 + 12 + 3)       # D_max + longest other op + entry (core.py bound)
        DIV['irq_latency'] = entry - pending

    def test_u_custom(self):
        user = [r for r in rows['u_custom'] if r[3] == 0 and not r[11]]
        self.assertEqual([r[2] for r in user], [CUSTOM[0], CUSTOM[8]])
        self.assertEqual(traps('u_custom'), [(8, USER + 8, 0, 0)])

    def test_u_ecall(self):
        user = [r for r in rows['u_ecall'] if r[3] == 0]
        self.assertEqual([r[1] for r in user], [USER, USER + 4])
        self.assertEqual(traps('u_ecall'), [(8, USER + 4, 0, 0)])
        trap = next(r for r in rows['u_ecall'] if r[11])
        self.assertEqual(trap[18], f'341={USER + 4:08x},342=00000008,343=00000000,300=00000000')
        self.assertEqual(final['u_ecall'][0], 9)

    def test_u_illegal(self):
        ins = [csr(0x300), csr(0x7c0), wr(0x340, 0), MRET, csr(0xb00)]
        self.assertEqual(traps('u_illegal')[:5], [(2, USER + 4 * k, ins[k], 0) for k in range(5)])
        self.assertEqual(traps('u_illegal')[5], (8, USER + 24, 0, 0))
        self.assertEqual(values('u_illegal'), [7])

    def test_u_counters(self):
        t = traps('u_counters')
        self.assertEqual([c for c, *_ in t], [2, 2, 2, 8])
        self.assertEqual([e for _, e, *_ in t[:3]], [USER + 4, USER + 16, USER + 24])
        ok = [r for r in rows['u_counters'] if r[3] == 0 and not r[11] and r[4] == 10]
        self.assertEqual([r[2] for r in ok], [csr(0xc00), csr(0xc02), csr(0xc80), csr(0xc82)])

    def test_u_wfi(self):
        self.assertEqual(traps('u_wfi_tw'), [(2, USER, WFI, 0), (8, USER + 4, 0, 0)])
        self.assertEqual(irqs('u_wfi'), [(0x80000007, USER + 4, 0)])
        wfi = next(r for r in rows['u_wfi'] if r[2] == WFI)
        self.assertEqual((wfi[3], wfi[11]), (0, 0))                       # wfi retired in U
        h = {r[4]: r[5] for r in rows['u_wfi'] if r[3] == 3 and r[4] in (11, 12)}
        self.assertEqual(h[11], 0x80000007)
        self.assertEqual(h[12] & 0x1888, 0)                                # MPP = U, MPIE = old MIE = 0, MIE = 0

    def test_mpp_warl(self):
        v = values('mpp_warl')
        self.assertEqual(v[0], 0x1800)                                     # reset MPP = M
        self.assertEqual(v[1] & 0x1800, 0x0000)                            # cleared to U, then 01 written: kept U
        self.assertEqual(v[2] & 0x1800, 0x0000)                            # 10 written: kept U
        self.assertEqual(v[3] & (1 << 17), 0)                              # mret to U cleared MPRV (read in handler)
        self.assertEqual(traps('mpp_warl'), [(8, USER, 0, 0)])

    def test_mprv(self):
        t = traps('mprv')
        self.assertEqual(t[0][:3], (5, t[0][1], 0x10000000))
        self.assertEqual(t[0][3], 3)                                        # the M-mode load faulted
        self.assertEqual(t[1][0], 11)                                       # second load passed (MPP = M), ecall
        self.assertEqual(values('mprv'), [9])

    def test_pmp_tor(self):
        self.assertEqual([(c, v) for c, _, v, p in traps('pmp_tor')],
                         [(7, USER), (7, 0x10000000), (5, 0x20000000), (7, 0x20000000), (8, 0)])

    def test_pmp_napot(self):
        self.assertEqual([(c, v) for c, _, v, p in traps('pmp_napot')],
                         [(5, 0x10001000), (7, 0x10000010), (7, 0x10002004), (8, 0)])

    def test_pmp_prio(self):
        self.assertEqual([(c, v) for c, _, v, p in traps('pmp_prio')], [(7, 0x10000020), (8, 0)])

    def test_pmp_fetch(self):
        self.assertEqual(traps('pmp_fetch')[0][:3], (1, USER, USER))
        self.assertEqual(values('pmp_fetch'), [1])

    def test_pmp_lock(self):
        t = traps('pmp_lock')
        self.assertEqual([(c, v, p) for c, _, v, p in t], [(7, 0x10000000, 3), (11, 0, 3)])
        v = values('pmp_lock')
        self.assertEqual(v[0], (0x10000000 >> 2) | ((0x1000 >> 3) - 1))  # pmpaddr0 locked
        self.assertEqual(v[1], 0)                                          # pmpaddr1 below locked TOR entry 2
        e0, e2 = NAPOT | R | L, TOR | R | W | X | L
        self.assertEqual(v[2], e2 << 16 | e0)                              # old pmpcfg0 returned by csrrw
        self.assertEqual(v[3], e2 << 16 | 0x9f << 8 | e0)                  # locked bytes 0, 2 kept; byte 1 0xff -> 0x9f
        self.assertEqual(v[4], 0x00001f00)                                 # 0x7f -> 0x1f; R=0 W=1 (0x02) -> 0


DIV = {}

if __name__ == '__main__':
    root = receipt('core2', stage='h2t2')
    data = root / 'images.txt'
    with data.open('w') as out:
        for name, code in images.items():
            print(name, len(code), 0, 20000, file=out)
            for word in code:
                print(f'{word:08x}', file=out)
    build(root, HERE / 'tb_core.sv')
    viv(root, 'xsim', 'tb_core', '-runall')
    text = (root / 'xsim.txt').read_text()
    if '\nCOMPLETE' not in text or re.search('^(Fatal|ERROR)', text, re.M):
        raise SystemExit('simulation failed')
    rows, logs, final = {}, {}, {}
    for name in images:
        logs[name] = text.split('BEGIN ' + name + '\n')[1].split('BEGIN ')[0]
        halt = re.search(r'^HALT (.*)', logs[name], re.M)[1].split()
        final[name] = [int(halt[0])] + [int(x, 16) for x in halt[1:]]
        rows[name] = []
        for i, line in enumerate((root / (name + '.trace')).read_text().splitlines()):
            fields = line.split()
            assert len(fields) == 19 and int(fields[0]) == i
            # Loads from never-written DMEM return X in simulation; keep them as -1 (no test compares them).
            rows[name].append([-1 if 'x' in x else int(x, 10 if j in (0, 3, 4) else 16)
                               for j, x in enumerate(fields[:-1])] + fields[-1:])
    with (root / 'tests.txt').open('w') as log:
        result = unittest.TextTestRunner(stream=log, verbosity=2).run(
            unittest.defaultTestLoader.loadTestsFromTestCase(Stage2))
    print((root / 'tests.txt').read_text())
    (root / 'measured.json').write_text(json.dumps(DIV, indent=2))
    sys.exit(not result.wasSuccessful())
