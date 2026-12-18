"""H2T-3 directed tests: PLIC, MEI, software-nested interrupts, UART RX, GPIO change flags (h2t_arch v0.3.3 §5, §6.2,
§6.3, §8; source 3/4 meaning as fixed in the H2T-3 ADR).
From repo root: ../venv/Scripts/python.exe -B v2/verify/h2t/core3.py [--slice]
Bench tb_core3.sv (tb_core.sv + stimulus); same trace columns as core.py / core2.py:
0 order, 1 pc, 2 insn, 3 priv, 4 rd, 5 rd value, 6 mem addr, 7 rmask, 8 wmask, 9 rdata, 10 wdata,
11 trap, 12 cause, 13 epc, 14 tval, 15 irq, 16 irq cause, 17 halt_mode, 18 CSR writes.
"""
import json
import re
import sys
import unittest

from run import HERE, receipt
from suites import build, viv
from core import csr, wr, load, store, li, i_type, EBREAK, ON, OFF, MRET, WFI, NOP
from isa_diff import b_type, r_type

PLIC = 0x0C000000
PEND, ENABLE, THR, CLAIM = PLIC + 0x1000, PLIC + 0x2000, PLIC + 0x200000, PLIC + 0x200004
UART_ST, UART_RX, GPIO_IN, GPIO_CHG = 0x20000104, 0x20000108, 0x20000204, 0x20000208
SEQ_CMD, SEQ_FLAGS, SEQ_ACK, SEQ_ST = 0x20001400, 0x200018C0, 0x20001410, 0x20001800
SIO = 0x20002000
HANDLER_AT = 0x400


def prio(i):
    return PLIC + 4 * i


def sw(addr, val):
    return li(1, addr) + li(2, val) + [store()]


def lw(addr, rd=10):
    return li(1, addr) + [i_type(0, 1, 2, rd, 3)]


def addi(rd, rs, imm):
    return i_type(imm, rs, 0, rd, 0x13)


def andi(rd, rs, imm):
    return i_type(imm, rs, 7, rd, 0x13)


def asm(items):
    """Resolve ('beq'|'bne', rs1, rs2, label) and ('L', label) entries; ints pass through."""
    pos, labels = 0, {}
    for it in items:
        if isinstance(it, tuple) and it[0] == 'L':
            labels[it[1]] = pos
        else:
            pos += 4
    out, pos = [], 0
    for it in items:
        if isinstance(it, tuple):
            if it[0] == 'L':
                continue
            op, rs1, rs2, label = it
            out.append(b_type(labels[label] - pos, rs2, rs1, {'beq': 0, 'bne': 1, 'blt': 4}[op]))
        else:
            out.append(it)
        pos += 4
    return out


def poll(addr, mask, label):
    """Wait until (word at addr) & mask != 0 (x7 scratch)."""
    return li(1, addr) + [('L', label), i_type(0, 1, 2, 7, 3), andi(7, 7, mask), ('beq', 7, 0, label)]


ECALL = 0x73
SETUP = li(3, HANDLER_AT) + [wr(0x305, 3), OFF]                      # direct mtvec, trap mode
MEI_ON = li(1, 0x800) + [wr(0x304, 1), csr(0x300, 6, 8, 0)]          # mie.MEIE, mstatus.MIE


def handler(body):
    """ecall ends the test (halt mode on, ebreak). Other synchronous traps skip the instruction (mepc += 4).
    Interrupts (mcause < 0) run body, then mret."""
    return asm([csr(0x342, rd=5), addi(6, 5, -11), ('beq', 6, 0, 'tail'), ('blt', 5, 0, 'irq'),
                csr(0x341, rd=4), addi(4, 4, 4), wr(0x341, 4), MRET,
                ('L', 'irq'), *body, MRET,
                ('L', 'tail'), ON, EBREAK])


def image(code, body=(), g=0, u=0, un=0, b0=0, b1=0, s=0, limit=20000):
    code = asm(SETUP + list(code) + [ECALL])
    assert len(code) <= HANDLER_AT // 4, len(code)
    return (code + [NOP] * (HANDLER_AT // 4 - len(code)) + handler(list(body)), (limit, g, u, un, b0, b1, s))


images = {}
CLAIM_COMPLETE = lw(CLAIM, 22) + li(1, CLAIM) + [store(rs=22), addi(10, 22, 0)]   # claim, complete, record id

# 1. Registers, gateway, claim side effect, access faults (pending is read-only, word-only, unmapped PLIC offset).
images['plic_regs'] = image(
    sw(prio(1), 0xff) + lw(prio(1)) + sw(prio(5), 3) + lw(prio(5)) + lw(prio(0)) +
    sw(ENABLE, 0xffffffff) + lw(ENABLE) + sw(THR, 0xfff) + lw(THR) + sw(THR, 0) +
    lw(PEND) + lw(CLAIM) + lw(PEND) + lw(CLAIM) + sw(CLAIM, 5) + lw(PEND) +
    sw(PEND, 1) + li(1, prio(1)) + [i_type(0, 1, 0, 10, 3)] + sw(PLIC + 0x3000, 1))
# 2. MEI taken: source 5 (UART TX idle, level high from reset), priority 1.
images['mei'] = image(sw(prio(5), 1) + sw(ENABLE, 1 << 5) + MEI_ON + [NOP, NOP],
                      [csr(0x342, rd=10)] + lw(CLAIM, 22) + sw(ENABLE, 0) + li(1, CLAIM) + [store(rs=22), addi(10, 22, 0)])
# 3. Priority, ties to the lowest id, threshold, MEIP in mip (MIE = 0: nothing is taken).
images['prio'] = image(
    sw(prio(4), 2) + sw(prio(5), 3) + sw(ENABLE, 0x30) + lw(CLAIM) + lw(CLAIM) + lw(CLAIM) + sw(CLAIM, 5) +
    sw(CLAIM, 4) + sw(THR, 2) + lw(CLAIM) + sw(CLAIM, 5) + sw(THR, 3) + lw(CLAIM) + [csr(0x344)] + sw(THR, 0) +
    [csr(0x344)] + sw(prio(4), 3) + lw(CLAIM) + sw(CLAIM, 4))
# 4. GPIO change: flag set by a pin edge, source 7, write-1-to-clear, no read side effect.
images['gpio'] = image(
    poll(GPIO_CHG, 3, 'w') + lw(GPIO_CHG) + lw(GPIO_CHG) + lw(GPIO_IN) + sw(prio(7), 1) + sw(ENABLE, 1 << 7) +
    CLAIM_COMPLETE + sw(GPIO_CHG, 2) + lw(GPIO_CHG) + sw(GPIO_CHG, 1) + lw(GPIO_CHG) + lw(PEND), g=300)
# 5. UART RX: byte 0xA5, read twice (no pop), status, source 6, pop by write.
images['uart_rx'] = image(
    poll(UART_ST, 4, 'w') + lw(UART_RX) + lw(UART_RX) + lw(UART_ST) + sw(prio(6), 1) + sw(ENABLE, 1 << 6) +
    CLAIM_COMPLETE + sw(UART_RX, 0) + lw(UART_ST) + lw(UART_RX) + lw(PEND), u=100, un=1, b0=0xA5)
# 6. RX overrun: two frames, the second is dropped; the pop clears valid and overrun.
images['uart_ovr'] = image(
    poll(UART_ST, 8, 'w') + lw(UART_RX) + lw(UART_ST) + sw(UART_RX, 0) + lw(UART_ST), u=100, un=2, b0=0x11, b1=0x22)
# 7. Stream input words available (source 3).
images['sio'] = image(
    sw(prio(3), 1) + sw(ENABLE, 1 << 3) + poll(PEND, 8, 'w') + CLAIM_COMPLETE + lw(SIO + 4) + lw(SIO) + lw(PEND),
    s=200)
# 8. Sequencer done (source 1) after EPOCH; error (source 2) after RUN of an unconfigured entry; ack of the flags.
images['seq'] = image(
    sw(prio(1), 1) + sw(prio(2), 1) + sw(ENABLE, 6) + sw(SEQ_CMD, 0) + poll(PEND, 6, 'w') + lw(PEND) + lw(SEQ_FLAGS) +
    CLAIM_COMPLETE + sw(SEQ_ACK, 1) + lw(SEQ_FLAGS) + sw(SEQ_CMD, (2 << 20) | (7 << 16)) + poll(PEND, 4, 'e') +
    lw(SEQ_ST) + CLAIM_COMPLETE + lw(PEND))
# 9. Software-nested interrupts (§5): source 4 (priority 1) is taken; its handler raises the threshold to 1, enables
#    source 5 at priority 3 and sets MIE, so source 5 preempts it; the inner handler disables and completes 5 and
#    returns into the outer one, which restores mepc/mstatus and completes 4.
nest_body = asm(lw(CLAIM, 22) + [addi(6, 22, -5), ('bne', 6, 0, 'outer'), addi(10, 22, 0)] + sw(ENABLE, 1 << 4) +
                sw(CLAIM, 5) + [MRET, ('L', 'outer'), addi(10, 22, 0), csr(0x341, rd=20), csr(0x300, rd=21)] +
                sw(THR, 1) + sw(prio(5), 3) + sw(ENABLE, 0x30) + [csr(0x300, 6, 8, 0), NOP, csr(0x300, 7, 8, 0),
                wr(0x341, 20), wr(0x300, 21)] + sw(THR, 0) + sw(ENABLE, 0) + sw(CLAIM, 4))
images['nest'] = image(sw(prio(4), 1) + sw(ENABLE, 1 << 4) + MEI_ON + [NOP, NOP], nest_body)

# Source 3 comes from a real FIFO push. Leave the word pending until claim.
latency_setup = sw(prio(3), 1) + sw(ENABLE, 8) + MEI_ON
service = lw(CLAIM) + lw(SIO) + sw(CLAIM, 3)
images['lat_wfi'] = image(latency_setup + [WFI], service, s=300)
divide = r_type(1, 4, 3, 4, 11)
images['lat_div'] = image(latency_setup + li(3, 77) + li(4, 7) + [addi(9, 0, 1), divide], service, s=-1)
images['controllers'] = image(sw(0x02000000, 1) + sw(prio(4), 3) + sw(ENABLE, 16) +
                              [csr(0x344)] + sw(THR, 3) + [csr(0x344)] + sw(THR, 0) +
                              lw(CLAIM) + [csr(0x344)] + sw(0x02000000, 0) + [csr(0x344)])


def values(name):
    return [r[5] for r in rows[name] if r[4] == 10 and not r[11] and not r[15]]


def traps(name):
    return [(r[12], r[14]) for r in rows[name] if r[11] and not r[17]]


def irqs(name):
    return [(r[16], r[13]) for r in rows[name] if r[15]]


class Stage3(unittest.TestCase):
    def test_controllers(self):
        self.assertEqual(values('controllers'), [0x888, 0x88, 4, 0x88, 0x80])
        self.assertEqual(traps('controllers'), [(11, 0)])

    def test_latency(self):
        for name, insn, delay in [('lat_wfi', WFI, 4), ('lat_div', divide, 23 + 2)]:
            with self.subTest(image=name):
                def first(tag):
                    return int(re.search(rf'^{tag} (\d+)', logs[name], re.M)[1])
                start = first('PUSH')
                self.assertEqual([first(k) - start for k in ('LIVE', 'PENDING')], [1, 2])
                self.assertEqual([c for c, _ in irqs(name)], [0x8000000b])
                i = next(i for i, r in enumerate(rows[name]) if r[15])
                self.assertEqual(rows[name][i-1][2], insn)
                self.assertEqual(first(f'EVENT {i-1}') - start, delay - 2)
                self.assertEqual(first(f'EVENT {i}') - start, delay - 1)
                self.assertEqual(first('VECTOR') - start, delay)
                self.assertEqual(values(name), [3, 0x5a5a0001])

    def test_plic_regs(self):
        self.assertEqual(values('plic_regs'), [7, 3, 0, 0x1fe, 7, 0x30, 5, 0x10, 0, 0x30])
        self.assertEqual(traps('plic_regs'), [(7, PEND), (5, prio(1)), (7, PLIC + 0x3000), (11, 0)])

    def test_mei(self):
        self.assertEqual([c for c, _ in irqs('mei')], [0x8000000b])
        self.assertEqual(values('mei'), [0x8000000b, 5])

    def test_prio(self):
        self.assertEqual(values('prio'), [5, 4, 0, 5, 0, 0x80, 0x880, 4])
        self.assertEqual(irqs('prio'), [])

    def test_gpio(self):
        self.assertEqual(values('gpio'), [1, 1, 1, 7, 1, 0, 0x30])

    def test_uart_rx(self):
        self.assertEqual(values('uart_rx'), [0xA5, 0xA5, 5, 6, 1, 0, 0x30])

    def test_uart_ovr(self):
        self.assertEqual(values('uart_ovr'), [0x11, 0xd, 1])

    def test_sio(self):
        self.assertEqual(values('sio'), [3, 1, 0x5a5a0001, 0x30])

    def test_seq(self):
        v = values('seq')
        self.assertEqual(v[0] & 6, 2)                    # EPOCH: done (source 1), no error
        self.assertEqual(v[1:3], [1, 1])                 # flags done_pending; claim -> 1
        self.assertEqual(v[3], 0)                        # ack cleared done_pending
        self.assertEqual(v[4] & 4, 4)                    # RUN of an unconfigured entry: sticky error
        self.assertEqual(v[5], 2)                        # claim -> 2
        self.assertEqual(v[6] & 6, 4)                    # error stays (cleared only by EPOCH), done stays clear

    def test_nest(self):
        i = irqs('nest')
        self.assertEqual([c for c, _ in i], [0x8000000b, 0x8000000b])
        self.assertLess(i[0][1], HANDLER_AT)             # outer taken in main code
        self.assertGreaterEqual(i[1][1], HANDLER_AT)     # inner taken inside the outer handler
        self.assertEqual(values('nest'), [4, 5])
        self.assertEqual(traps('nest'), [(11, 0)])       # returned to main code and ended by its ecall


if __name__ == '__main__':
    sliced = sys.argv[1:] == ['--slice']
    if sys.argv[1:] and not sliced:
        raise SystemExit('usage: core3.py [--slice]')
    root = receipt('core3_slice' if sliced else 'core3', stage='h2t5')
    with (root / 'images.txt').open('w') as out:
        for name, (code, (limit, g, u, un, b0, b1, s)) in images.items():
            print(name, len(code), 0, limit, g, u, un, f'{b0:x}', f'{b1:x}', s, file=out)
            for word in code:
                print(f'{word:08x}', file=out)
    build(root, HERE / 'tb_core3.sv', *(['-d', 'H2T_REQ_SLICE'] if sliced else []))
    viv(root, 'xsim', 'tb_core3', '-runall')
    text = (root / 'xsim.txt').read_text()
    if '\nCOMPLETE' not in text or re.search('^(Fatal|ERROR)', text, re.M):
        raise SystemExit('simulation failed')
    rows, logs = {}, {}
    for name in images:
        logs[name] = text.split('BEGIN ' + name + '\n')[1].split('BEGIN ')[0]
        rows[name] = []
        for i, line in enumerate((root / (name + '.trace')).read_text().splitlines()):
            fields = line.split()
            assert len(fields) == 19 and int(fields[0]) == i
            rows[name].append([-1 if 'x' in x else int(x, 10 if j in (0, 3, 4) else 16)
                               for j, x in enumerate(fields[:-1])] + fields[-1:])
    with (root / 'tests.txt').open('w') as log:
        result = unittest.TextTestRunner(stream=log, verbosity=2).run(
            unittest.defaultTestLoader.loadTestsFromTestCase(Stage3))
    print((root / 'tests.txt').read_text())
    (root / 'values.json').write_text(json.dumps({n: [hex(v) for v in values(n)] for n in images}, indent=1))
    sys.exit(not result.wasSuccessful())
