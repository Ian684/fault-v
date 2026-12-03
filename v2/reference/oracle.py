"""Independent full INT8 reference (oracle) for the faultv2 causal Conv1D model.

Deliberately shares NO compute code with v2/runtime: every window is recomputed
from scratch by explicit per-output dot products over the true global stream
(index < 0 is zero, per layer), and requantization is written with Python ints.
Semantics: v2/spec/numeric_contract.md.
"""
import numpy as np


def rqnt8(acc: int, M: int, sh: int, zp: int = 0) -> int:
    """Fault-V RQNT8: exact acc*M, round-half-away-from-zero >> sh, + zp, clamp int8."""
    scaled = int(acc) * int(M)
    mag = -scaled if scaled < 0 else scaled
    if sh:
        mag = (mag + (1 << (sh - 1))) >> sh
    v = (-mag if scaled < 0 else mag) + zp
    return 127 if v > 127 else (-128 if v < -128 else v)


def relu_rqnt8(acc, M, sh):
    v = rqnt8(acc, M, sh)
    return v if v > 0 else 0


class Oracle:
    def __init__(self, model):
        self.m = model
        self.convs = [dict(c, W=np.array(c["weight"], dtype=np.int64), B=[int(b) for b in c["bias"]])
                      for c in model["convs"]]
        f1 = model["fc1"]
        self.W1 = np.array(f1["weight"], dtype=np.int64)
        self.B1 = [int(b) for b in f1["bias"]]
        self.f1 = f1
        self.W2 = np.array(model["fc2"]["weight"], dtype=np.int64)
        self.B2 = [int(b) for b in model["fc2"]["bias"]]
        self.T = model["arch"]["window"]
        for c in model["convs"]:
            self.T //= c["s"]
        self.total_stride = model["arch"]["window"] // self.T

    def _layer(self, li, lo, hi, below):
        """Outputs [lo,hi] of conv layer li. below(idx_lo, idx_hi) -> (cin, n) array of inputs."""
        c = self.convs[li]
        k, s, cout = c["k"], c["s"], c["cout"]
        in_lo, in_hi = lo * s + s - k, hi * s + s - 1
        X = below(in_lo, in_hi)  # columns are global input indices in_lo..in_hi
        out = np.zeros((cout, hi - lo + 1), dtype=np.int64)
        for n in range(lo, hi + 1):
            if n < 0:
                continue  # per-layer zero padding
            for co in range(cout):
                acc = c["B"][co]
                for i in range(k):
                    col = n * s + s - 1 - i - in_lo
                    acc += int(np.dot(c["W"][co, :, i], X[:, col]))
                out[co, n - lo] = relu_rqnt8(acc, c["M"], c["shift"])
        return out

    def window(self, x, t_end):
        """Classify the window whose last sample has global index t_end. x: int8 stream (np.int64)."""
        if (t_end + 1) % self.total_stride:
            raise ValueError("window end not aligned to the total stride (unsupported phase)")
        N = (t_end + 1) // self.total_stride  # L3 frames 0..N-1 exist; window uses N-T..N-1

        def raw(lo, hi):
            v = np.zeros((1, hi - lo + 1), dtype=np.int64)
            for g in range(lo, hi + 1):
                if 0 <= g < len(x):
                    v[0, g - lo] = int(x[g])
                elif g >= len(x):
                    raise IndexError("future sample")
            return v

        def mk(li, below):
            return lambda lo, hi: self._layer(li, lo, hi, below)

        l1 = mk(0, raw)
        l2 = mk(1, l1)
        l3 = mk(2, l2)
        frames = l3(N - self.T, N - 1)  # (C, T)
        if self.f1.get("input") == "frame_sum":  # GAP head: exact integer per-channel sum of the T frames
            feat = np.array([sum(int(v) for v in frames[c]) for c in range(frames.shape[0])], dtype=np.int64)
        else:
            feat = frames.T.reshape(-1)  # frame-major f*C + c
        hidden = []
        for j in range(self.W1.shape[0]):
            acc = self.B1[j] + int(np.dot(self.W1[j], feat))
            hidden.append(relu_rqnt8(acc, self.f1["M"], self.f1["shift"]))
        logits = [self.B2[k] + int(np.dot(self.W2[k], np.array(hidden, dtype=np.int64)))
                  for k in range(self.W2.shape[0])]
        best = 0
        for k in range(1, len(logits)):
            if logits[k] > logits[best]:  # ties -> lowest index
                best = k
        return dict(frames=frames, feat=feat, hidden=hidden, logits=logits, cls=best)
