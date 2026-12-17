"""H2T-2 PMP checker test (naturally aligned 1/2/4-byte accesses, as the core issues) against a byte-level reference model written from spec h2t_arch §7 (privileged spec 1.12 rules, G = 0).
From repo root: ../venv/Scripts/python.exe -B v2/verify/h2t/pmp.py [N]"""
import json
import random
import sys

from run import HERE, V2, receipt
from suites import viv


def region(i, cfg, addr):
    """Byte range [lo, hi) of entry i, or None when OFF."""
    mode = cfg[i] >> 3 & 3
    if mode == 0:
        return None
    if mode == 1:
        return (0 if i == 0 else addr[i - 1] << 2), addr[i] << 2
    if mode == 2:
        return addr[i] << 2, (addr[i] << 2) + 4
    t = 0
    while t < 32 and addr[i] >> t & 1:
        t += 1
    size = 1 << (t + 3)
    base = ((addr[i] << 2) | 3) & ~(size - 1)
    return base, base + size


def ref(cfg, addr, a, n, m, perm):
    for i in range(16):
        r = region(i, cfg, addr)
        if r is None:
            continue
        hit = [r[0] <= x < r[1] for x in range(a, a + n)]
        if not any(hit):
            continue
        if not all(hit):
            return 0
        if m and not cfg[i] >> 7:
            return 1
        return int(bool(cfg[i] & perm))
    return int(m)


def case(rng):
    cfg, addr = [], []
    anchors = [0, 0x100, 0x4000, 0x10000000, 0x10001000, 0x20000000, 0xfffffff0, rng.getrandbits(32)]
    for i in range(16):
        mode = rng.choice([0, 0, 1, 2, 3, 3]) if rng.random() < 0.5 else 0
        c = mode << 3 | rng.getrandbits(3) | (0x80 if rng.random() < 0.3 else 0)
        if not c & 1 and c & 2:
            c &= ~2                                   # stored cfg is always legal (R = 0 forces W = 0)
        cfg.append(c)
        base = rng.choice(anchors) + rng.randrange(-64, 64)
        if mode == 3:
            k = rng.randrange(0, 33)
            w = ((base & 0xffffffff) >> 2) & ~((1 << k) - 1) & 0xffffffff
            addr.append(w | ((1 << k) - 1) >> 1 if k else w & ~1)
        else:
            addr.append(((base & 0xffffffff) >> 2) & 0xffffffff)
    n = rng.choice([1, 2, 4])
    live = [region(i, cfg, addr) for i in range(16) if region(i, cfg, addr)]
    if live and rng.random() < 0.8:
        lo, hi = rng.choice(live)
        a = rng.choice([lo, hi, lo - 1, hi - 1, hi - 2, hi - 3, lo + 1, lo - 2]) + rng.randrange(-2, 3)
    else:
        a = rng.getrandbits(32)
    a &= 0xffffffff & ~(n - 1)                       # naturally aligned: the only accesses the core issues
    return cfg, addr, a, n, rng.getrandbits(1), rng.choice([1, 2, 4])


n = int(sys.argv[1]) if len(sys.argv) > 1 else 50000
root = receipt('pmp', extra=[HERE / 'tb_pmp.sv'], stage='h2t2')
rng = random.Random(20261217)
cases = [case(rng) for _ in range(n)]
with (root / 'pmp_vec.txt').open('w') as f:
    for cfg, addr, a, nb, m, perm in cases:
        c = ''.join(f'{x:02x}' for x in reversed(cfg))
        d = ''.join(f'{x:08x}' for x in reversed(addr))
        print(c, d, f'{a:08x}', nb, m, perm, file=f)
viv(root, 'xvlog', '--sv', V2 / 'rtl/h2t/h2t_pmp.sv', HERE / 'tb_pmp.sv')
viv(root, 'xelab', 'tb_pmp', '-s', 'tb_pmp', '--debug', 'off')
viv(root, 'xsim', 'tb_pmp', '-runall')
got = [int(x) for x in (root / 'pmp_out.txt').read_text().split()]
want = [ref(*c) for c in cases]
bad = [i for i, (g, w) in enumerate(zip(got, want)) if g != w]
result = {'vectors': n, 'simulated': len(got), 'mismatches': len(bad), 'first_mismatches': bad[:10],
          'denied': want.count(0), 'allowed': want.count(1),
          'verdict': 'PASS' if len(got) == n and not bad else 'FAIL'}
(root / 'result.json').write_text(json.dumps(result, indent=2))
print(result)
for i in bad[:3]:
    print(cases[i], 'got', got[i], 'want', want[i])
sys.exit(result['verdict'] != 'PASS')
