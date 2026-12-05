# G6 (E31): independent brute-force count for tb_cert_exh.sv (explicit box corners). Run from v2/: ../venv/Scripts/python verify/cert_exh/brute_count.py
# Expected: pair 949,776 and class 812,592 certified checks.
import itertools, sys
sys.path.insert(0, "verify/state")
import numpy as np
from gen_cert import cert_trace
K, H = 3, 2
vals = (-1, 0, 1)
def brute(W2, B2, U, h, s, scheme):
    pts = list(itertools.product(*[[h[j]] if j < s else range(U[j] + 1) for j in range(H)]))
    Z = [[B2[k] + sum(W2[k][j] * p[j] for j in range(H)) for k in range(K)] for p in pts]
    res = None
    for k in range(K - 1, -1, -1):
        if scheme == 0: ok = all(min(z[k] - z[m] for z in Z) > 0 for m in range(K) if m != k)
        else: ok = all(min(z[k] for z in Z) > max(z[m] for z in Z) for m in range(K) if m != k)
        if ok: res = k
    return res
cnt = {0: 0, 1: 0}; mism = {0: 0, 1: 0}; ex = None
for w in itertools.product(vals, repeat=6):
    W2 = [list(w[0:2]), list(w[2:4]), list(w[4:6])]
    for b in itertools.product(vals, repeat=3):
        for U in itertools.product(range(3), repeat=2):
            for h in itertools.product(range(U[0] + 1), range(U[1] + 1)):
                for sc in (0, 1):
                    tr = cert_trace(np.array(h), np.array(U), np.array(W2), np.array(b), sc)
                    for s in range(H + 1):
                        bf = brute(W2, b, U, h, s, sc)
                        cnt[sc] += bf is not None
                        if (bf is None) != (tr[s] is None) or (bf is not None and bf != tr[s]):
                            mism[sc] += 1
                            if ex is None: ex = (W2, b, U, h, s, sc, bf, tr[s])
print("brute certified", cnt, "cert_trace mismatches", mism, "first", ex)
