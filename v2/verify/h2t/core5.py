"""P1 SoC directed tests, h2t_arch sections 3-8 and abi_v1 section 3."""
import re
import runpy
import sys
import unittest

from run import HERE, V2, receipt
from suites import build, viv, ISA
from core import csr, wr, load, store, li, EBREAK, NOP, ON, MASK, custom
from core2 import SETUP, ALL, USER, TO_USER, HANDLER, ECALL, image, pmp, R, W, X, L, TOR, NA4, NAPOT
from core3 import sw, lw, addi, andi, asm, SEQ_CMD, SEQ_ACK, SEQ_ST, SEQ_FLAGS, CLAIM, PEND, ENABLE, prio

ORACLE = V2.parent / 'final/design/reference.py'
dsp = runpy.run_path(str(ORACLE))
images = {}
rows, logs = {}, {}
DM = 0x10000000
MAGIC = 0x12345678


def register(name, code):
    images[name] = code, (30000, 0, 0, 0, 0, 0, 0)


# First match wins even with an overlapping lower-priority grant. Stop at
# mtvec on fetch faults (skipping would just fault again for no-match).
fetch = {'tor': pmp(0, TOR | R, USER//4 + 1) + ALL,
         'na4': pmp(0, NA4 | R, USER//4) + ALL,
         'none': [], 'exec': pmp(0, NA4 | X, USER//4)}
for name, entries in fetch.items():
    register('fetch_'+name, image(SETUP + entries + TO_USER, [addi(10, 0, 42)], [ON, EBREAK]))

# Locked TOR from zero must permit machine instruction fetch, deny data,
# and resist attempts to overwrite both the address and permissions.
locked = [('tor', TOR, DM//4+1), ('na4', NA4, DM//4),
          ('eight', NAPOT, DM//4), ('all', NAPOT, MASK)]
for name, mode, addr in locked:
    cfg = L | mode | X
    code = SETUP + sw(DM, MAGIC) + sw(DM+8, 99) + pmp(0, cfg, addr)
    code += [wr(0x3b0, 0), wr(0x3a0, 0), csr(0x3b0), csr(0x3a0)]
    code += lw(DM) + (lw(DM+4) if name == 'eight' else [])
    if name != 'all':
        code += lw(DM+8)
    register('read_'+name, image(code + [ECALL]))

# Four-byte NA4 grant followed by a wider grant. Both unaligned accesses
# span the boundary. Section 4.2 gives alignment precedence over PMP.
register('cross', image(SETUP + sw(DM, MAGIC) + sw(DM+4, 99) +
                        pmp(0, NA4 | R | W, DM//4) + ALL + TO_USER,
                        li(1, DM) + [load(2), store(2, rs=0), load(), load(4), ECALL]))

FENCE, FENCE_I = 0x0ff0000f, 0x100f
register('fences', image(SETUP + sw(DM, MAGIC) + [wr(0x340, 2), FENCE, load(), FENCE_I,
                                                  addi(10, 2, 0), csr(0x340), load(), ECALL]))

vectors = [(0x7fffffff, 1), (0x80000000, -1), (0x80008000, 0x80008000),
           (0x7f807f80, 0x01ffff01), (0x80808080, 0x80808080),
           (3, 0x10001), (-3, 0x10001), (-1, 0x7fffffff)]
program, answers = [], []
for op, index in dsp['OPS'].items():
    for a, b in vectors:
        acc = 0x7fffffff if a & 1 else 0x80000000
        word = custom[index] | 1 << 15 | 2 << 20
        program += li(1, a) + li(2, b) + li(10, acc) + [word]
        answers.append((word, 10, dsp['execute'](op, a, b, acc)))
register('dsp', program + [EBREAK])

# Independent address list from section 3. No CSR setup before M reads.
fixed = {0x300: 0x1800, 0x301: 0x40901100, 0x344: 0x80, 0x7c0: 1, 0xf13: 0x20001}
zeros = {0x30a, 0x310, 0x31a, 0x320, *range(0x323, 0x340),
         *(base+i for base in (0xb00, 0xb80) for i in range(3, 32))}
addresses = sorted({*fixed, *zeros, 0x304, 0x305, 0x306, *range(0x340, 0x344),
                    *range(0x3a0, 0x3a4), *range(0x3b0, 0x3c0), *range(0xf11, 0xf16),
                    0xb00, 0xb02, 0xb80, 0xb82, *range(0xc00, 0xc20), *range(0xc80, 0xca0)})
reads = [csr(a) for a in addresses]
register('csr_m', reads + [EBREAK])
for gate in (0, 7):
    # Move the common handler above the full sweep.
    setup = li(3, 0x800) + SETUP[2:] + ALL + li(1, gate) + [wr(0x306)] + TO_USER
    code = setup + [NOP]*(USER//4-len(setup)) + reads + [ECALL]
    register('csr_u'+str(gate), code + [NOP]*(512-len(code)) + HANDLER)

# Exercise ignored writes with all ones and the PMP arrays with A=OFF.
writebacks = {a: (-1, 0) for a in sorted(zeros)}
writebacks.update({a: (a, a) for a in range(0x3b0, 0x3c0)})
writebacks.update({a: (0x01010101, 0x01010101) for a in range(0x3a0, 0x3a4)})
writebacks.update({0x344: (-1, 0x80), 0x343: (0x80000000, 0x80000000),
                   0x340: (0x7fffffff, 0x7fffffff), 0x306: (1, 1)})
code = []
for a, (value, _) in writebacks.items():
    code += li(1, value) + [wr(a), csr(a)]
register('writes', code + [EBREAK])


def config(index, words):
    return [ins for i, val in enumerate(words) for ins in sw(0x20001000+4*(index+i), val)]


def idle(label):
    return li(1, SEQ_ST) + [('L', label), lw(SEQ_ST, 7)[-1], andi(7, 7, 2), ('bne', 7, 0, label)]


epoch = sw(SEQ_CMD, 0)
start = epoch + idle('init') + sw(SEQ_ACK, 1)
recover = epoch + idle('reset') + lw(SEQ_ST) + lw(SEQ_FLAGS) + [EBREAK]
run = sw(SEQ_CMD, 2 << 20)
# Ring 0 has four slots. CONV position 0 needs frame 0. DENSE_RING
# with k=1 after two byte frames starts at byte offset 1.
rings = config(0, [0, 4, 4]) + config(4, [8, 4, 4])
conv = config(0x40, [32, 0x10001, 0x10004, 32, 1, 48, 1, 0])
input4 = sw(SEQ_CMD, 0x100004)
input1 = sw(SEQ_CMD, 0x100001)
cases = {
    'badcmd': (start + run, 5, 0),
    'stale': (rings + conv + start + sw(SEQ_CMD, 0x200001), 1, 0),
    'overwrite': (rings + start + input4 + input1, 2, 0),
    'align': (config(0, [0, 4, 1]) + config(0x40, [1, 0x10001, 0x10001, 32, 1, 48, 1, 64])
              + start + sw(SEQ_CMD, 0x100002) + run, 3, 0),
}
register('conv', asm(rings + conv + start + input4 + sw(SEQ_CMD, 0x200003) + idle('conv')
                     + lw(SEQ_ST) + lw(SEQ_ST+0x44) + lw(SEQ_ST+4) + recover))


def dense(groups=1, weight=32, dst=256):
    return config(0x40, [2, 0, groups << 16 | 1, weight, groups, 16, 1, 512 << 16 | dst])


gateway = sw(prio(8), 3) + sw(ENABLE, 1 << 8)
cases.update(length=(dense(0) + start + run, 4, 1),
             range=(dense(weight=5120) + start + gateway + run, 4, 2),
             overlap=(dense(dst=32) + start + run, 4, 3))
# Complete while high, re-claim, W1C, complete again. Source 2 is independent.
service = (lw(SEQ_FLAGS) + lw(PEND) + lw(CLAIM) + lw(CLAIM) + sw(CLAIM, 8) + lw(CLAIM)
           + sw(SEQ_ACK, 2) + lw(SEQ_FLAGS) + sw(CLAIM, 8) + lw(CLAIM) + lw(PEND))
for name, (prefix, cause, sub) in cases.items():
    register(name, asm(prefix + idle('bad') + lw(SEQ_ST) + (service if sub == 2 else [])
                       + sw(SEQ_CMD, 0x300001) + lw(SEQ_ST) + recover))

# Physical map rejection during EPOCH fill, independent of descriptor validation.
# Repair the invalid ring before retrying EPOCH.
register('fill', asm(config(0, [5120, 1, 4]) + epoch + idle('failed') + lw(SEQ_ST)
                     + lw(SEQ_FLAGS) + config(0, [0]) + epoch + idle('retry')
                     + lw(SEQ_ST) + lw(SEQ_FLAGS) + sw(SEQ_ACK, 2) + lw(SEQ_FLAGS) + [EBREAK]))

# One long output. Cancel before the last group and verify no result escapes.
# Observe the result latch after EPOCH separately from sticky error status.
register('abort', asm(dense(128) + start + sw(DM+4*256, MAGIC) + run + lw(SEQ_ST)
                      + sw(SEQ_CMD+4, 1) + idle('drain') + lw(SEQ_ST) + lw(SEQ_ST+12)
                      + lw(DM+4*256) + recover[:-1] + lw(SEQ_ST+12, 11) + [EBREAK]))


def values(name):
    return [r[5] for r in rows[name] if r[4] == 10 and not r[11]]


class Closure(unittest.TestCase):
    def check_end(self, name, faults=()):
        trace = rows[name]
        self.assertFalse(any(r[15] for r in trace))
        self.assertEqual([(r[12], r[14]) for r in trace[:-1] if r[11]], list(faults))
        self.assertEqual((trace[-1][2], trace[-1][11:13], trace[-1][17]), (EBREAK, [1, 3], 1))

    def test_fetch(self):
        for key in fetch:
            with self.subTest(key=key):
                name = 'fetch_'+key
                pc = USER+4 if key == 'exec' else USER
                self.check_end(name, [(1, pc)])
                self.assertEqual(values(name), [42] if key == 'exec' else [])
                self.assertEqual([(r[3], r[13]) for r in rows[name][:-1] if r[11]], [(0, pc)])

    def test_locked(self):
        for key, mode, address in locked:
            with self.subTest(key=key):
                name = 'read_'+key
                second = [(5, DM+4)] if key == 'eight' else []
                self.check_end(name, [(5, DM), *second, (11, 0)])
                self.assertEqual(values(name), [address, L | mode | X] + ([] if key == 'all' else [99]))

    def test_cross(self):
        self.check_end('cross', [(4, DM+2), (6, DM+2), (8, 0)])
        self.assertEqual(values('cross'), [MAGIC, 99])

    def test_fences(self):
        self.check_end('fences', [(2, FENCE_I), (11, 0)])
        self.assertEqual(values('fences'), [MAGIC]*4)
        fence, = [r for r in rows['fences'] if r[2] == FENCE]
        self.assertEqual((fence[4], fence[7:9], fence[11], fence[18]), (0, [0, 0], 0, '-'))
        self.assertEqual(rows['fences'][fence[0]+1][1], fence[1]+4)

    def test_dsp(self):
        self.check_end('dsp')
        self.assertEqual([(r[2], r[4], r[5]) for r in rows['dsp'] if r[2] & 127 == 11], answers)

    def test_csr_reads(self):
        self.assertEqual(len(addresses), 195)
        for name, gate in [('csr_m', None), ('csr_u0', 0), ('csr_u7', 7)]:
            machine = gate is None
            ticks = [int(t) for t in re.findall(r'^EVENT \d+ (\d+)', logs[name], re.M)]
            events, retired, faults = [], 0, []
            for r in rows[name]:
                if r[3] == (3 if machine else 0) and r[2] & 0x707f == 0x2073:
                    events.append((r, retired))
                retired += not r[11]
            self.assertEqual(len(events), len(addresses))
            for i, (a, (r, count)) in enumerate(zip(addresses, events)):
                with self.subTest(name=name, address=hex(a)):
                    self.assertEqual((r[1], r[2]), ((0 if machine else USER)+4*i, csr(a)))
                    if not machine and not (gate and (a & ~0x80) in (0xc00, 0xc01, 0xc02)):
                        self.assertEqual((r[4], r[11:15]), (0, [1, 2, r[1], csr(a)]))
                        faults.append((2, csr(a)))
                    else:
                        # No counter writes. mtime and mcycle advance each bench clock.
                        expected = fixed.get(a, 0)
                        if a in (0xb00, 0xc00, 0xc01):
                            expected = ticks[r[0]]
                        if a in (0xb02, 0xc02):
                            expected = count
                        self.assertEqual((r[11], r[4], r[5]), (0, 10, expected))
            self.check_end(name, faults + ([] if machine else [(8, 0)]))

    def test_writes(self):
        self.check_end('writes')
        self.assertEqual(values('writes'), [v for _, v in writebacks.values()])

    def test_recovery(self):
        for name, (_, cause, sub) in cases.items():
            with self.subTest(name=name):
                self.check_end(name)
                status = 0x10005 | cause << 4 | sub << 8
                irq = [2, 0x134, 8, 0, 8, 0, 0, 0x34] if sub == 2 else []
                self.assertEqual(values(name), [status, *irq, status, 0x20001, 1])

    def test_conv(self):
        self.check_end('conv')
        self.assertEqual(values('conv'), [0x10001, 2, 3, 0x20001, 1])

    def test_fill(self):
        self.check_end('fill')
        self.assertEqual(values('fill'), [0x244, 2, 0x10001, 3, 1])

    def test_abort(self):
        self.check_end('abort')
        self.assertEqual(values('abort'), [0x10003, 0x10001, 0x11, MAGIC, 0x20001, 1])


if __name__ == '__main__':
    sys.path.insert(0, str(HERE.parent/'coverage'))
    from functional import rows as parse
    root = receipt('core5', [ORACLE, HERE.parent/'coverage/functional.py',
                             ISA/'directed.py', ISA/'isa_diff.py'], stage='p1')
    with (root/'images.txt').open('w') as out:
        for name, (code, args) in images.items():
            print(name, len(code), 0, *args, file=out)
            for word in code:
                print(f'{word:08x}', file=out)
    build(root, HERE/'tb_core3.sv')
    viv(root, 'xsim', 'tb_core3', '-runall')
    text = (root/'xsim.txt').read_text()
    if '\nCOMPLETE' not in text or re.search('^(Fatal|ERROR)', text, re.M):
        raise SystemExit('simulation failed')
    for name in images:
        rows[name] = list(parse(root/(name+'.trace')))
        logs[name] = text.split('BEGIN '+name+'\n')[1].split('BEGIN ')[0]
    with (root/'tests.txt').open('w') as log:
        result = unittest.TextTestRunner(stream=log, verbosity=2).run(
            unittest.defaultTestLoader.loadTestsFromTestCase(Closure))
    print((root/'tests.txt').read_text())
    sys.exit(not result.wasSuccessful())
