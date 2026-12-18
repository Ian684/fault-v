"""H2T-4 SoC tests. Run core4.py, then core4.py --mutant (expect test_interleave to fail)."""
import argparse
import json
import re
import sys
import unittest

from run import HERE, receipt
from suites import ISA, build, viv
from core import EBREAK, li, store, i_type
from core3 import SEQ_CMD, SEQ_ST, SEQ_FLAGS, sw, lw, asm, image, addi, andi

SEQ, DM = 0x20001000, 0x10000000
HI, SLOT, RD, MASK, XM = [SEQ + n for n in (0x200, 0x220, 0x240, 0x260, 0x300)]
RHI, RSLOT, RRD, RMASK, RXM = [SEQ_ST + n for n in (0x40, 0x60, 0x80, 0xc4, 0x300)]


def fields(n):
    return [(w + 4*r, s + 4*r) for w, s in ((HI, RHI), (SLOT, RSLOT), (RD, RRD))
            for r in range(n)] + [(XM + 4*i, RXM + 4*i) for i in range(16)]


def config(addr, words):
    return [ins for i, word in enumerate(words) for ins in sw(addr + 4*i, word)]


def job(cmd):
    # Poll busy in x7. Record final status in x11 to catch sticky errors.
    label = object()
    return sw(SEQ_CMD, cmd) + li(1, SEQ_ST) + [
        ('L', label), i_type(0, 1, 2, 11, 3), andi(7, 11, 2), ('bne', 7, 0, label)]


def program(code):
    return asm(code + [EBREAK]), (100000, 0, 0, 0, 0, 0, 0)


def regs():
    code = lw(RMASK) + sw(MASK, 0xffffffea) + lw(RMASK) + sw(XM, 7) + lw(SEQ_ST)
    pairs = fields(5)
    for i, (w, _) in enumerate(pairs):
        code += sw(w, 0x81828384 + i*0x04040404)
        if i == 0:
            code += lw(SEQ_ST)
    for _, s in pairs:
        code += lw(s)
    # Pre-EPOCH RELEASE succeeds. Invalid RUN enters S_ERR, where new stores are ignored.
    code += job(0x300034) + lw(RRD) + sw(SEQ_CMD, 0x270000)
    for w in (HI, SLOT, RD, MASK, XM):
        code += sw(w, 0)
    for s in (SEQ_ST, RHI, RSLOT, RRD, RMASK, RXM):
        code += lw(s)
    return program(code + job(0) + lw(RXM))


BUSY = [HI, SLOT, RD, MASK, XM]


def busy():
    # Long fill of ring 1 only. Trap handler skips each rejected store.
    code = config(SEQ+16, [0, 2048, 4]) + sw(SEQ+0x100, 3) + sw(MASK, 2) + sw(XM, 9)
    code += sw(SEQ_CMD, 0) + lw(RXM)
    for w in BUSY:
        code += sw(w, 1)
    code += lw(DM, 7)  # waits for completion
    for s in (RHI, RSLOT, RRD, RMASK, RXM):
        code += lw(s)
    return image(code)


def mask():
    code = config(SEQ, [0, 2, 4]) + config(SEQ+16, [2, 2, 4]) + sw(SEQ+0x100, 7)
    code += job(0) + config(DM, [10, 12, 20, 22])
    for r in range(2):
        code += job(0x100002 + (r << 16)) + job(0x300001 + (r << 16))
        code += sw(DM+8*r, 11+10*r) + job(0x100001 + (r << 16))  # wrap to slot 0
    code += sw(XM, 0x1615) + sw(MASK, 1) + job(0)
    for s in (DM, DM+4, DM+8, DM+12, RHI, RSLOT, RRD, RHI+4, RSLOT+4, RRD+4,
              RXM, RMASK, SEQ_ST, SEQ_FLAGS):
        code += lw(s)
    return program(code + sw(MASK, 0) + job(0) + lw(DM+8) + lw(DM+12) + lw(RXM) + lw(SEQ_ST))


# Two CONVs, four channels each. First sums previous + (model+1)*current,
# second adds a model-specific bias. Three slots per ring force wraparound.
def base(m):
    return 64 + 16*m


def setup(m):
    code = []
    for r in range(3):
        code += config(SEQ+16*r, [base(m)+3*r, 3, 4])
    for e, k in enumerate((2, 1)):
        weights = 24*m + 8*e
        code += config(SEQ+0x100+32*e, [
            0x100 | (e << 2) | ((e+1) << 5), 0x10000+k, 4+(k << 16),
            weights, k, 24*m+12+4*e, 1, 0])
    return code + sw(SEQ+0x140, 3 | (2 << 2))  # track output maxima


def params(m):
    words = []
    for i in range(4):
        words += [1 << (8*i), (m+1) << (8*i)]
    return words + [1 << (8*i) for i in range(4)] + [0]*4 + [m+1]*4 + [0]*4


def context(m, restore, corrupt=False):
    code = []
    for i, (w, s) in enumerate(fields(3)):
        mem = DM + 0x200 + m*128 + 4*i
        code += lw(mem if restore else s, 8)
        if corrupt and w == SLOT:
            code += [addi(8, 8, 1)]
        code += li(1, w if restore else mem) + [store(rs=8)]
    return code


def frames(m, start, end):
    code = []
    for n in range(start, end):
        addr = DM + 4*(base(m) + n % 3)
        code += sw(addr, (1 + m*9 + n)*0x01010101)
        code += job(0x100001) + job(0x200001+n) + job(0x210001+n)
        code += lw(addr+24, 10+m*2) + lw(RXM, 14+m) + job(0x320001+n)
    return code


def interleave(mutant):
    code = []
    # Snapshot B's initial state, then start A. Reuse all three ring IDs.
    for m in (1, 0):
        code += setup(m) + job(0)
        if m:
            code += context(m, False)
    for m, start, end in [(0, 0, 2), (1, 0, 3), (0, 2, 6), (1, 3, 6)]:
        if m or start:
            code += setup(m) + context(m, True, mutant and m == 0)
        code += frames(m, start, end)
        if end < 6:
            code += context(m, False)
    return program(code)


def values(name, rd=10):
    return [int(row[5], 16) for row in rows[name] if row[4] == str(rd) and row[11] == '0']


class Stage4(unittest.TestCase):
    def test_regs(self):
        expected = [0, 10, 0, 1]
        for i, (w, _) in enumerate(fields(5)):
            width = 32 if w >= XM else 15 if SLOT <= w < RD else 16
            expected.append((0x81828384 + i*0x04040404) % (1 << width))
        self.assertEqual(values('regs'), expected + [52, 0x55, expected[4], expected[9], 52, 10, 0, expected[19]])

    def test_busy(self):
        self.assertEqual(values('busy'), [0, 0xffff, 0, 0, 2, 9])
        self.assertEqual([(int(r[12], 16), int(r[14], 16)) for r in rows['busy']
                          if r[11] == '1' and r[17] == '0'], [(7, w) for w in BUSY] + [(11, 0)])

    def test_mask(self):
        self.assertEqual(values('mask'), [0, 0, 21, 22, 0xffff, 1, 0, 2, 0, 1,
                                          0x1615, 1, 0x20001, 1, 0, 0, 0, 0x30001])

    def test_interleave(self):
        for m in (0, 1):
            solo = 'solo' + str(m)
            inputs = [0] + [1 + m*9 + n for n in range(6)]
            oracle = [(a + (m+1)*(b+1))*0x01010101 for a, b in zip(inputs, inputs[1:])]
            self.assertEqual(values(solo, 10+2*m), oracle)
            slots, maxima = bytearray(4), []
            for n, word in enumerate(oracle):
                slots[n % 3] = word & 255
                maxima.append(int.from_bytes(slots, 'little'))
            self.assertEqual(values(solo, 14+m), maxima)
            self.assertEqual(values('mixed', 10+2*m), values(solo, 10+2*m))
            self.assertEqual(values('mixed', 14+m), values(solo, 14+m))


def write_images(root, mutant=False):
    images = dict(regs=regs(), busy=busy(), mask=mask(), mixed=interleave(mutant))
    for m in (0, 1):
        images['solo'+str(m)] = program(setup(m) + job(0) + frames(m, 0, 6))
    with (root/'images.txt').open('w') as out:
        for name, (code, header) in images.items():
            data = params(0) + params(1)
            assert len(code) <= 4096
            print(name, len(code), len(data), *header, file=out)
            for word in code + data:
                print(f'{word:08x}', file=out)
    return list(images)


def cert_bench(template):
    assert template.count('fault_v_soc #(') == 1
    return template.replace('fault_v_soc #(', 'fault_v_soc #(.SEQ_CERT(1),')


def check_traces(root, images):
    global rows
    rows = {}
    for name in images:
        rows[name] = [line.split() for line in (root/(name+'.trace')).read_text().splitlines()]
        for i, row in enumerate(rows[name]):
            assert len(row) == 19 and int(row[0]) == i
        assert rows[name][-1][11:13] == ['1', '00000003'], name
        if name != 'busy':
            assert all(r[11] == '0' for r in rows[name][:-1]), name
            assert all(v & 4 == 0 for v in values(name, 11)), name
    (root/'values.json').write_text(json.dumps({n: {r: values(n, r) for r in (10, 12, 14, 15)}
                                                for n in images}, indent=1))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--mutant', action='store_true')
    mutant = parser.parse_args().mutant
    root = receipt('core4', extra=[ISA/'isa_diff.py', ISA/'directed.py'], stage='h2t4')
    if mutant:
        (root/'MUTANT.txt').write_text('Mixed only: increment restored A input slot_hi by one. Expect test_interleave failure.\n')
    images = write_images(root, mutant)
    bench = root/'tb_core3.sv'
    bench.write_text(cert_bench((HERE/bench.name).read_text()))
    build(root, bench)
    viv(root, 'xsim', 'tb_core3', '-runall')
    log = (root/'xsim.txt').read_text()
    if '\nCOMPLETE' not in log or re.search('^(Fatal|ERROR)', log, re.M):
        raise SystemExit('simulation failed')
    check_traces(root, images)
    with (root/'tests.txt').open('w') as out:
        result = unittest.TextTestRunner(stream=out, verbosity=2).run(
            unittest.defaultTestLoader.loadTestsFromTestCase(Stage4))
    print((root/'tests.txt').read_text())
    sys.exit(not result.wasSuccessful())
