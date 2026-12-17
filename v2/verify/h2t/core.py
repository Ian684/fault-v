"""Run the SoC once for a batch of directed images or an external images.txt."""
import re
import sys
import unittest
from pathlib import Path

from run import HERE, receipt
from suites import ISA, build, viv

sys.path.insert(0, str(ISA))
from isa_diff import i_type, s_type, j_type
from directed import li, EBREAK


def csr(addr, f=2, rs=0, rd=10):
    return addr << 20 | rs << 15 | f << 12 | rd << 7 | 0x73


def wr(a, r=1):
    return csr(a, 1, r, 0)


def load(off=0, size=2, base=1):
    return i_type(off, base, size, 10, 3)


def store(off=0, size=2, base=1, rs=2):
    return s_type(off, rs, base, size)


ON, OFF = csr(0x7c0, 6, 1, 0), csr(0x7c0, 7, 1, 0)
MRET, WFI, NOP = 0x30200073, 0x10500073, 0x13
START = li(3, 0x203) + [wr(0x305, 3), csr(0x300, 6, 8, 0), OFF]
STOP = [ON, EBREAK]
HANDLER = [csr(0x341, rd=4), i_type(4, 4, 0, 4, 0x13), wr(0x341, 4), MRET]
MASK = 0xffffffff


def vector(code, handler):
    assert len(code) <= 128
    return code + [NOP]*(128-len(code)) + handler


# address, instruction, mcause, mtval, manifest halt code
faults = {
    'jal': (0, j_type(2, 5), 0, 30, 2),
    'illegal': (0, 0xffffffff, 2, MASK, 1),
    'fencei': (0, 0x100f, 2, 0x100f, 1),
    'ro': (0, wr(0xc00, 0), 2, wr(0xc00, 0), 1),
    'ro_zero_reg': (0, csr(0xf11, 2, 1), 2, csr(0xf11, 2, 1), 1),
    'missing': (0, csr(0x302), 2, csr(0x302), 1),
    'break': (0, EBREAK, 3, 28, 9),
    'ecall': (0, 0x73, 11, 0, 8),
    'load_align': (0x40000001, load(), 4, 0x40000001, 4),
    'store_align': (0x10000002, store(), 6, 0x10000002, 5),
    'load_access': (0x40000000, load(), 5, 0x40000000, 6),
    'store_access': (0x40000000, store(), 7, 0x40000000, 7),
    'clint_align': (0x02000002, load(), 5, 0x02000002, 6),
    'clint_byte': (0x02000000, store(size=0), 7, 0x02000000, 7),
    'plic_align': (0x0c000001, store(), 7, 0x0c000001, 7),
    'narrow_cmd': (0x20001400, store(size=0), 7, 0x20001400, 7),
    'narrow_pop': (0x20002000, load(size=1), 5, 0x20002000, 6),
    'bad_ack': (0x20001410, load(), 5, 0x20001410, 6),
    'bad_status': (0x200018c0, store(), 7, 0x200018c0, 7),
    'no_cert': (0x20001408, store(), 7, 0x20001408, 7),
    'uart': (0x20000104, store(), 7, 0x20000104, 7),
    'dma': (0x20000304, store(), 7, 0x20000304, 7),
}
images = {}
for name, (addr, ins, cause, val, halt) in faults.items():
    code = START + li(1, addr) + [ins]
    images[name] = vector(code + STOP, HANDLER)
    if name not in ('narrow_pop', 'narrow_cmd', 'plic_align'):
        images[name+'_halt'] = [NOP]*5 + li(1, addr) + [ins, EBREAK]
for target in (0x4000, 0x20001000, 0x10000000, 0x02000000):
    code = li(1, target) + [i_type(0, 1, 0, 5, 0x67)]
    images[f'fetch{target}'] = vector(START+code, STOP)
    images[f'fetch{target}_halt'] = code

images['csr'] = li(1, -1) + [wr(0x300), csr(0x300), wr(0x304), csr(0x304), wr(0x306),
    csr(0x306), wr(0x342), csr(0x342), wr(0x341), csr(0x341), wr(0x301), csr(0x301),
    csr(0xf13), csr(0xf11, 7), csr(0x344), csr(0x340, 5, 3), csr(0x340, 6, 4),
    csr(0x340, 7, 2), csr(0x340, 2, 1), csr(0x340, 3, 1), csr(0x340), EBREAK]
images['zero'] = [csr(a) for a in [0xf12,0xf14,0xf15,0x30a,0x31a,0x310,0x320,0x323,0x33f,
                                   0xb03,0xb9f,0xc03,0xc9f]] + [EBREAK]
images['cycle'] = li(1,-1) + [wr(0xb80), csr(0xc80), wr(0xb00), csr(0xb00), csr(0xc80), EBREAK]
images['inst'] = li(1,-1) + [wr(0xb82), csr(0xc82), wr(0xb02), csr(0xb02), csr(0xc82), EBREAK]
images['time'] = li(1,0x0200bff8)+li(2,-1)+[store(4),store(),csr(0xc81),csr(0xc01),load(4),EBREAK]
images['carry'] = li(1,-1)+[wr(0xb00),NOP,csr(0xc80),wr(0xb02),NOP,csr(0xc82)] + \
    li(1,0x0200bff8)+li(2,-1)+[store(),csr(0xc81),EBREAK]
timer = li(1,0x02004000)+li(2,150)+[store(),load(),load(4)]+li(2,128)+[wr(0x304,2),WFI]
images['timer'] = vector(START+timer+STOP, li(2,-1)+[store(4),csr(0x344),MRET])
images['masked'] = [OFF]+timer+STOP
images['halt_wfi'] = [csr(0x300,6,8,0)]+timer+[EBREAK]
images['software'] = vector(START+li(1,0x02000000)+li(2,-1)+[store(),load(),csr(0x344),wr(0x304,2)]+STOP,
                            [store(rs=0),wr(0x304,0),csr(0x344),MRET])
images['flags'] = li(1,0x20001000)+[store(0x400,rs=0)]+li(2,1)+[store(0x410)]+ \
    li(2,0x300000)+[store(0x400)]+li(1,0x200018c0)+[load(),load()]+ \
    li(2,1)+[store(-0x4b0),load(),EBREAK]
images['memory'] = li(1,0x10000000)+li(2,0x12345678)+[store(),store(2,0),load(2,0),load(),EBREAK]
images['narrow_legacy'] = li(1,0x20001400)+[store(size=0)]


def run_irq(delay):
    # Dense buffer at layer 1. EPOCH initializes its operands. A CPU
    # load fences the fill, then another competes with RUN for DMEM.
    code = START + li(1,0x20001000) + li(6,0x10000000)
    for offset, value in [(4,128),(8,4),(0x120,2),(0x128,0x200001),
                          (0x12c,0),(0x130,32),(0x134,80),(0x13c,0x200064),(0x400,0)]:
        code += li(2,value)+[store(offset)]
    code += [load(base=6)] + li(4,0x02004000) + li(2,1024) + [store(base=4)]
    code += li(2,128)+[wr(0x304,2)]+li(4,0x0200bff8)+li(5,1024-delay)+li(2,0x210000)
    code += [store(base=4,rs=5),store(0x400),load(base=6)] + STOP
    return vector(code,[wr(0x304,0),MRET])


images['run_first'] = run_irq(10)
images['run_blocked'] = run_irq(11)
custom = [((n >= 4) << 25) | ((n if n < 4 else n-4) << 12) | 0x50b for n in range(12)]
images['custom'] = [NOP, *custom, EBREAK]
images['legacy_csrrw'] = [0x30001073, csr(0x300), EBREAK]
images['irq_custom'] = vector(START + li(1,0x02004000) + li(2,1024) + [store()] +
    li(2,128) + [wr(0x304,2)] + li(1,0x0200bff8) + li(2,1017) +
    [store(),custom[8]] + STOP, [wr(0x304,0),MRET])


def values(name):
    return [r[5] for r in rows[name] if r[4]==10]


def numbers(name, key):
    return [int(x) for x in re.findall('^'+key+r' (\d+)', logs[name], re.M)]


class Core(unittest.TestCase):
    def test_exceptions(self):
        for name, (addr, ins, cause, val, halt) in faults.items():
            with self.subTest(name=name):
                r = rows[name][7]
                self.assertEqual(r[1:6], [28,ins,3,0,0])
                self.assertEqual(r[11:18], [1,cause,28,val,0,0,0])
                self.assertEqual(r[18], f'341=0000001c,342={cause:08x},343={val:08x},300=00001880')
                self.assertEqual(rows[name][8][1], 512)
                # H2T-2: mret sets MPP <- U (spec §4.3); H2T-1 had MPP fixed at M (ADR-0032 deviation, now removed).
                self.assertEqual(rows[name][11][18], '300=00000088')
                self.assertEqual(rows[name][12][1], 32)
                self.assertNotIn('BUS ',logs[name])
                self.assertIn(f'DEBUG {cause:08x} {halt:x} 0000001c {val:08x}',logs[name])
                self.assertEqual(final[name], [9,36,0,32,cause,val,0x0088,12,0])

    def test_halts(self):
        for name, (_, _, cause, val, halt) in faults.items():
            if name+'_halt' in rows:
                with self.subTest(name=name):
                    self.assertEqual(final[name+'_halt'],[halt,28,0 if cause in (2,3) else val,0,0,0,0x1800,7,0])
                    self.assertEqual(rows[name+'_halt'][-1][18],'-')
        self.assertEqual(final['narrow_legacy'][0],7)
        self.assertIn('BUS ',logs['narrow_legacy'])

    def test_fetch(self):
        for a in (0x4000,0x20001000,0x10000000,0x02000000):
            self.assertEqual(rows[f'fetch{a}'][8][11:15], [1,1,a,a])
            self.assertEqual(final[f'fetch{a}_halt'][:4], [3,a,a,0])

    def test_csrs(self):
        # H2T-2: MPP is WARL 00/11 (spec §3), so writing 0 keeps MPP = 00; all ones sets MPP = 11, MPRV and TW.
        self.assertEqual(values('legacy_csrrw'),[0x0000])
        self.assertEqual(rows['legacy_csrrw'][0][18],'300=00000000')
        self.assertEqual(values('csr'),[0x221888,0x888,7,0x8000000f,0xfffffffc,0x40901100,
                                       0x20001,0,128,0,3,7,5,MASK,0])
        self.assertEqual(values('zero'),[0]*13)

    def test_counters(self):
        for key in ('cycle','time'):
            self.assertEqual(numbers(key,key.upper()+'_ZERO'),[numbers(key,key.upper()+'_WRAP')[0]+1])
        self.assertEqual(values('cycle'),[MASK,MASK,0])
        self.assertEqual(values('inst'),[MASK,MASK,0])
        self.assertEqual(final['inst'][7],1)
        self.assertEqual(values('carry'),[1,1,1])
        self.assertEqual(values('time')[::2],[0,0])
        self.assertGreater(values('time')[1],0)

    def test_timer(self):
        for key in ('timer','masked','halt_wfi'):
            self.assertGreater(len(numbers(key,'WAIT')),50)
            self.assertEqual(values(key)[:2],[150,0])
            self.assertEqual(final[key][0],9)
            self.assertEqual(final[key][7],len(rows[key])-1-(key=='timer'))
            if key!='timer':
                self.assertFalse(any(r[15] for r in rows[key]))
        i = next(i for i,r in enumerate(rows['timer']) if r[15])
        prev,irq = rows['timer'][i-1:i+1]
        self.assertEqual(prev[2],WFI)
        self.assertEqual(irq[13:17],[prev[1]+4,0,1,0x80000007])
        self.assertEqual(values('timer')[-1],0)
        self.assertEqual(numbers('timer','PENDING')[:2],[150,151])
        self.assertIn(f'EVENT {i} 151 ',logs['timer'])

    def test_software(self):
        self.assertEqual(values('software'),[1,136,128])
        self.assertEqual([r[16] for r in rows['software'] if r[15]],[0x80000003])

    def test_run_latency(self):
        for name,delta in [('run_first',1),('run_blocked',2)]:
            busy = numbers(name,'BUSY')
            start = max(b for b in busy if b-1 not in busy)
            pending = numbers(name,'PENDING')[0]
            i = next(i for i,r in enumerate(rows[name]) if r[15])
            entry = int(re.search(f'EVENT {i} (\\d+)',logs[name])[1])
            duration = busy[-1]-start+1
            self.assertEqual(pending,start+delta)
            self.assertGreater(duration,32)
            self.assertLessEqual(entry-pending,duration+12+3)
            self.assertEqual(rows[name][i][16],0x80000007)
            if delta==2:
                self.assertGreater(entry,busy[-1])
                self.assertEqual(rows[name][i-1][7],15)
            print(name,start,duration,pending,entry)

    def test_flags(self):
        self.assertEqual(values('flags'),[1,1,0])

    def test_custom_latency(self):
        ticks = [int(t) for t in re.findall(r'^EVENT \d+ (\d+)',logs['custom'],re.M)]
        durations = [b-a for a,b in zip(ticks,ticks[1:13])]
        self.assertEqual([r[2] for r in rows['custom'][1:13]],custom)
        self.assertEqual(final['custom'][7],13)
        self.assertEqual(max(durations),12)
        events = rows['irq_custom']
        i = next(i for i,r in enumerate(events) if r[15])
        self.assertEqual(events[i-1][2],custom[8])
        self.assertEqual(events[i][13],events[i-1][1]+4)
        pending = numbers('irq_custom','PENDING')[0]
        cycles = [int(t) for t in re.findall(r'^EVENT \d+ (\d+)',logs['irq_custom'],re.M)]
        self.assertTrue(cycles[i-2] < pending < cycles[i-1])
        self.assertLessEqual(cycles[i]-pending,12+3)
        print('custom cycles', durations, 'MTIP', pending, 'entry', cycles[i])

    def test_memory(self):
        self.assertEqual(values('memory'),[0x78,0x12785678])
        self.assertEqual(rows['memory'][5][6:11],[0x10000000,0,4,0,0x780000])
        self.assertEqual(rows['memory'][6][6:11],[0x10000000,4,0,0x12785678,0])


if __name__ == '__main__':
    root = receipt('trace' if len(sys.argv)>1 else 'core')
    data = root/'images.txt'
    if len(sys.argv)>1:
        data.write_bytes(Path(sys.argv[1]).read_bytes())
        words = iter(data.read_text().split())
        names = set()
        for name in words:
            if not re.fullmatch(r'[A-Za-z0-9_-]+',name) or name.lower() in names:
                raise ValueError('invalid or duplicate image name')
            names.add(name.lower())
            ni,nd,limit = (int(next(words)) for _ in range(3))
            if not (0 < ni <= 4096 and 0 <= nd <= 4096 and 0 < limit < 2**31):
                raise ValueError('invalid image sizes')
            for _ in range(ni+nd):
                if not re.fullmatch(r'[A-Fa-f0-9]{1,8}',next(words)):
                    raise ValueError('invalid image word')
        if not names:
            raise ValueError('empty image file')
    else:
        with data.open('w') as out:
            for name, code in images.items():
                print(name,len(code),0,3000,file=out)
                for word in code:
                    print(f'{word:08x}',file=out)
    build(root,HERE/'tb_core.sv')
    viv(root,'xsim','tb_core','-runall')
    text = (root/'xsim.txt').read_text()
    if '\nCOMPLETE' not in text or re.search('^(Fatal|ERROR)',text,re.M):
        raise SystemExit('simulation failed')
    if len(sys.argv)>1:
        sys.exit()
    rows,logs,final = {},{},{}
    for name in images:
        logs[name] = text.split('BEGIN '+name+'\n')[1].split('BEGIN ')[0]
        halt = re.search(r'^HALT (.*)',logs[name],re.M)[1].split()
        final[name] = [int(halt[0])]+[int(x,16) for x in halt[1:]]
        rows[name] = []
        for i,line in enumerate((root/(name+'.trace')).read_text().splitlines()):
            fields = line.split()
            assert len(fields)==19 and int(fields[0])==i
            rows[name].append([int(x,10 if j in (0,4) else 16) for j,x in enumerate(fields[:-1])] + fields[-1:])
    with (root/'tests.txt').open('w') as log:
        result = unittest.TextTestRunner(stream=log,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Core))
    print((root/'tests.txt').read_text())
    sys.exit(not result.wasSuccessful())
