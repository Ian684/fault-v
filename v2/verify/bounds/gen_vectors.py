"""Golden vectors for fv2_margin_cert: real pilot windows (CWRU tune, hop 128) + random arithmetic stress.

Expected values come from an independent pure-Python-int model of the update rule (not the RTL).
Line format:  I L0..L{P-1}            (init)
              S h U D0..D{P-1} E0..E{P-1} cert cls   (step and expected state after it)
"""
import json
import os
import random
import sys

import numpy as np

V2 = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(V2, "runtime"))
sys.path.insert(0, os.path.join(V2, "models", "cwru_pilot"))
import data  # noqa: E402
from stream_sim import CertifiedHead, StreamEngine, relu_rq  # noqa: E402


def certify(L, K):
    for k in range(K):
        if all(L[k * (K - 1) + q] > 0 for q in range(K - 1)):
            return 1, k
    return 0, 0


def emit_sequence(f, K, init_L, steps):
    """steps: list of (h, U, Dcol). Pure python int reference of the update."""
    L = list(init_L)
    ce = 0
    f.write("0 " + " ".join(str(v) for v in L) + "\n")
    for h, U, D in steps:
        if h > U or U > 127:
            ce = 1  # input contract violated: box no longer sound -> never certify until next init
        L = [L[p] + D[p] * h - min(0, D[p] * U) for p in range(len(L))]
        assert all(-(1 << 31) <= v < (1 << 31) for v in L), "WL=32 overflow in reference"
        c, k = certify(L, K)
        if ce:
            c, k = 0, 0
        f.write("1 %d %d %s %s %d %d %d\n" % (h, U, " ".join(map(str, D)), " ".join(map(str, L)), c, k, ce))


def main(model_path, out, n_windows=300, n_random=300, seed=7):
    model = json.load(open(model_path))
    hd = CertifiedHead(model)
    K, H = hd.K, hd.H
    pairs = [(k, m) for k in range(K) for m in range(K) if k != m]
    Dm = [[int(hd.W2[k][j] - hd.W2[m][j]) for j in range(H)] for k, m in pairs]
    order = hd._w2_order
    tune = data.recordings("tune")
    cnt = 0
    with open(out, "w") as f:
        for r in tune:
            x = data.quantize_signal(r["signal"], model["input_scale"])
            eng = StreamEngine(model, 128)
            eng.push(x)
            for t_end in range(1023, len(x), 128 * 9):
                frames, fmax = eng.frames_for_window(t_end)
                feat = frames.T.reshape(-1)
                U = relu_rq(hd.B1 + (hd.Pos * fmax[None, :]).sum(axis=1), hd.M1, hd.S1)
                hvals = relu_rq(hd.B1 + hd.W1 @ feat, hd.M1, hd.S1)
                init = [int(hd.B2[k] - hd.B2[m]) + sum(min(0, Dm[p][j] * int(U[j])) for j in range(H))
                        for p, (k, m) in enumerate(pairs)]
                steps = [(int(hvals[j]), int(U[j]), [Dm[p][j] for p in range(len(pairs))]) for j in order]
                emit_sequence(f, K, init, steps)
                cnt += 1
                if cnt >= n_windows:
                    break
            if cnt >= n_windows:
                break
        rng = random.Random(seed)
        for i in range(n_random):  # arithmetic stress incl. extremes
            init = [rng.randint(-2_000_000, 2_000_000) for _ in pairs]
            steps = []
            for j in range(H):
                U = rng.choice([0, 1, 127, rng.randint(0, 127)])
                h = rng.choice([0, U, rng.randint(0, U)])
                D = [rng.choice([-254, 254, 0, -1, 1, rng.randint(-254, 254)]) for _ in pairs]
                steps.append((h, U, D))
            emit_sequence(f, K, init, steps)
        P = len(pairs)
        # directed: exact-zero margins (must NOT certify), one-above-zero (must certify), contract violations
        emit_sequence(f, K, [0] * P, [(5, 9, [0] * P)] * 3)
        for k in range(K):
            init = [(1 if p // (K - 1) == k else -1) for p in range(P)]
            emit_sequence(f, K, init, [(0, 0, [0] * P), (3, 3, [0] * P)])
            init0 = [(0 if p // (K - 1) == k else -1) for p in range(P)]
            emit_sequence(f, K, init0, [(0, 0, [0] * P)])
        emit_sequence(f, K, [100] * P, [(9, 3, [1] * P), (0, 0, [0] * P)])      # h > U
        emit_sequence(f, K, [100] * P, [(128, 200, [-1] * P)])                # U > 127, h >= 128
        emit_sequence(f, K, [100] * P, [(200, 255, [254] * P)])
    print(f"wrote {out}: {cnt} real windows + {n_random} random sequences, {H} steps each")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
