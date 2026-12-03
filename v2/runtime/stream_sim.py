"""Exact streaming engine + certified head for the faultv2 causal Conv1D model (G0 pilot).

Independent of v2/reference/oracle.py (vectorized numpy, own requant). State lives in
fixed-capacity rings; every slot carries its global index + epoch tag and every read
checks the tag, so a stale or overwritten value raises instead of being used.
"""
import numpy as np


def rqnt8_vec(acc, M, sh):
    s = acc.astype(np.int64) * np.int64(M)
    mag = np.abs(s)
    if sh:
        mag = (mag + (np.int64(1) << (sh - 1))) >> sh
    v = np.where(s < 0, -mag, mag)
    return np.clip(v, -128, 127)


def relu_rq(acc, M, sh):
    return np.maximum(rqnt8_vec(acc, M, sh), 0)


class StaleRead(Exception):
    pass


class Ring:
    def __init__(self, channels, cap):
        self.cap = cap
        self.buf = np.zeros((channels, cap), dtype=np.int64)
        self.tag = np.full(cap, -1, dtype=np.int64)
        self.epoch = np.full(cap, -1, dtype=np.int64)
        self.meta_max = np.zeros(cap, dtype=np.int64)  # per-frame max (bound metadata)

    def write(self, idx, col, epoch):
        p = idx % self.cap
        self.buf[:, p] = col
        self.tag[p] = idx
        self.epoch[p] = epoch
        self.meta_max[p] = int(col.max()) if col.size else 0

    def read(self, lo, hi, epoch):
        """Columns lo..hi; negative indices are zero padding."""
        out = np.zeros((self.buf.shape[0], hi - lo + 1), dtype=np.int64)
        for g in range(max(lo, 0), hi + 1):
            p = g % self.cap
            if self.tag[p] != g or self.epoch[p] != epoch:
                raise StaleRead(f"index {g} not resident (slot holds {self.tag[p]}, epoch {self.epoch[p]})")
            out[:, g - lo] = self.buf[:, p]
        return out

    def read_meta(self, lo, hi, epoch):
        self.read(lo, hi, epoch)  # tag check
        return np.array([self.meta_max[g % self.cap] for g in range(lo, hi + 1)], dtype=np.int64)


class Plan:
    """Static buffer plan: ring capacities from receptive field + hop (in input samples)."""

    def __init__(self, model, hop):
        self.convs = model["convs"]
        self.window = model["arch"]["window"]
        strides = [c["s"] for c in self.convs]
        self.total_stride = int(np.prod(strides))
        if hop % self.total_stride or hop <= 0 or hop > self.window:
            raise ValueError(f"hop {hop} unsupported: must be a positive multiple of {self.total_stride} <= window")
        self.hop = hop
        self.T = self.window // self.total_stride
        # cumulative stride of each layer's output (in samples)
        cum = []
        acc = 1
        for s in strides:
            acc *= s
            cum.append(acc)
        self.cum = cum
        caps = []
        for li, c in enumerate(self.convs):
            new_out = hop // cum[li]
            if li + 1 < len(self.convs):
                nx = self.convs[li + 1]
                new_next = hop // cum[li + 1]
                # next layer's new outputs read inputs [n*s+s-k, n*s+s-1] for new n: span
                cap = new_next * nx["s"] + nx["k"] - nx["s"]
                caps.append(max(cap, new_out))
            else:
                caps.append(self.T)
        self.caps = caps

    def state_bytes(self):
        """INT8 activations + 1 B per-frame max metadata on the last ring + 4 B tag per slot (pilot accounting)."""
        b = 0
        for c, cap in zip(self.convs, self.caps):
            b += c["cout"] * cap + 4 * cap
        b += self.caps[-1]
        return b


class StreamEngine:
    def __init__(self, model, hop):
        self.m = model
        self.plan = Plan(model, hop)
        self.W = [np.array(c["weight"], dtype=np.int64) for c in model["convs"]]
        self.B = [np.array(c["bias"], dtype=np.int64) for c in model["convs"]]
        self.rings = [Ring(c["cout"], cap) for c, cap in zip(model["convs"], self.plan.caps)]
        self.epoch = 0
        self.reset()

    def reset(self):
        """Stream discontinuity / model update: invalidate all state (cold restart)."""
        self.epoch += 1
        self.x = []  # raw samples of current epoch (input ring is the sensor buffer)
        self.done = [0, 0, 0]  # next output index to compute per layer
        self.macs = 0

    def _compute_layer(self, li, upto):
        c = self.m["convs"][li]
        k, s = c["k"], c["s"]
        for n in range(self.done[li], upto):
            lo, hi = n * s + s - k, n * s + s - 1
            if li == 0:
                X = np.zeros((1, hi - lo + 1), dtype=np.int64)
                for g in range(max(lo, 0), hi + 1):
                    X[0, g - lo] = self.x[g]
            else:
                X = self.rings[li - 1].read(lo, hi, self.epoch)
            # X[:, j] is input index lo+j ; weight tap i multiplies input n*s+s-1-i = hi - i
            acc = self.B[li] + np.einsum("oci,ci->o", self.W[li], X[:, ::-1])
            self.rings[li].write(n, relu_rq(acc, c["M"], c["shift"]), self.epoch)
            self.macs += self.W[li].size
        self.done[li] = max(self.done[li], upto)

    def push(self, samples):
        self.x.extend(int(v) for v in samples)

    def frames_for_window(self, t_end, recompute=False):
        """Return (C,T) last-layer frames and per-frame max for window ending at t_end."""
        if (t_end + 1) % self.plan.total_stride:
            raise ValueError("unaligned window end")
        if recompute:  # B6: dense full window recomputation in the same engine
            saved = (self.done[:], self.rings)
            self.rings = [Ring(c["cout"], 10**6) for c in self.m["convs"]]
            N = (t_end + 1) // self.plan.total_stride
            need = [0, 0, 0]
            lo3 = N - self.plan.T
            lo2 = lo3 * self.m["convs"][2]["s"] + self.m["convs"][2]["s"] - self.m["convs"][2]["k"]
            lo1 = lo2 * self.m["convs"][1]["s"] + self.m["convs"][1]["s"] - self.m["convs"][1]["k"]
            need = [max(lo1, 0), max(lo2, 0), max(lo3, 0)]
            self.done = need[:]
            for li in range(3):
                self._compute_layer(li, (t_end + 1) // self.plan.cum[li])
            fr = self.rings[2].read(N - self.plan.T, N - 1, self.epoch)
            mx = self.rings[2].read_meta(N - self.plan.T, N - 1, self.epoch)
            self.done, self.rings = saved
            return fr, mx
        # advance one last-layer frame at a time (interleaved layers), as the hardware engine would
        ts = self.plan.total_stride
        for b in range(self.done[2] * ts + ts, t_end + 2, ts):
            for li in range(3):
                self._compute_layer(li, b // self.plan.cum[li])
        N = (t_end + 1) // self.plan.total_stride
        return (self.rings[2].read(N - self.plan.T, N - 1, self.epoch),
                self.rings[2].read_meta(N - self.plan.T, N - 1, self.epoch))


class CertifiedHead:
    """FC1(ReLU, RQNT8) -> FC2 logits -> argmax (ties: lowest index), with conservative early certification.

    bound: 'static' x in [0,127]; 'meta' x in [0, max of its frame] (metadata stored with each frame).
    test : 'class' per-class logit intervals; 'pair' pairwise margins with weight differences.
    order: frame processing order. check_every: frames between certificate checks.
    """

    def __init__(self, model, bound="meta", test="pair", order="newest", check_every=1):
        f1, f2 = model["fc1"], model["fc2"]
        self.W1 = np.array(f1["weight"], dtype=np.int64)
        self.B1 = np.array(f1["bias"], dtype=np.int64)
        self.M1, self.S1 = f1["M"], f1["shift"]
        self.W2 = np.array(f2["weight"], dtype=np.int64)
        self.B2 = np.array(f2["bias"], dtype=np.int64)
        self.H, F = self.W1.shape
        self.K = self.W2.shape[0]
        C = model["convs"][-1]["cout"]
        self.C = C
        self.T = F // C
        W1f = self.W1.reshape(self.H, self.T, C)
        self.W1f = W1f
        self.Pos = np.clip(W1f, 0, None).sum(axis=2)  # (H,T) sum of positive weights per frame
        self.Neg = np.clip(W1f, None, 0).sum(axis=2)
        self.bound, self.test, self.check_every = bound, test, check_every
        if order == "newest":
            self.order = list(range(self.T - 1, -1, -1))
        elif order == "oldest":
            self.order = list(range(self.T))
        elif order == "weight":  # offline, weights only: frames with largest |W1| mass first
            self.order = list(np.argsort(-np.abs(W1f).sum(axis=(0, 2)), kind="stable"))
        else:
            raise ValueError(order)
        self.D = {(k, j): self.W2[k] - self.W2[j] for k in range(self.K) for j in range(self.K) if k != j}

    def full(self, frames):
        feat = frames.T.reshape(-1)
        h = relu_rq(self.B1 + self.W1 @ feat, self.M1, self.S1)
        z = self.B2 + self.W2 @ h
        return int(np.argmax(z)), z, h  # np.argmax returns first max -> lowest index on ties

    def run(self, frames, fmax):
        """Returns dict(cls, certified, frames_done, macs, bound_ops, checks, logits or None)."""
        frames_T = frames.T  # (T,C)
        acc = self.B1.copy()
        macs = 0
        ops = 0
        xmax = fmax if self.bound == "meta" else np.full(self.T, 127, dtype=np.int64)
        lo_rem = (self.Neg * xmax[None, :]).sum(axis=1)  # (H,) remaining-suffix lower bound
        hi_rem = (self.Pos * xmax[None, :]).sum(axis=1)
        if self.bound == "meta":
            ops += 2 * self.H * self.T  # metadata-driven bound initialisation (not free)
        checks = 0
        for step, f in enumerate(self.order, 1):
            acc = acc + self.W1f[:, f, :] @ frames_T[f]
            macs += self.H * self.C
            lo_rem = lo_rem - self.Neg[:, f] * xmax[f]
            hi_rem = hi_rem - self.Pos[:, f] * xmax[f]
            ops += 2 * self.H
            if step == self.T:
                break
            if step % self.check_every:
                continue
            checks += 1
            hl = relu_rq(acc + lo_rem, self.M1, self.S1)
            hu = relu_rq(acc + hi_rem, self.M1, self.S1)
            ops += 2 * self.H
            k, cost = self._certify(hl, hu)
            ops += cost
            if k is not None:
                return dict(cls=k, certified=True, frames_done=step, macs=macs, bound_ops=ops, checks=checks,
                            logits=None)
        h = relu_rq(acc, self.M1, self.S1)
        z = self.B2 + self.W2 @ h
        macs += self.K * self.H
        return dict(cls=int(np.argmax(z)), certified=False, frames_done=self.T, macs=macs, bound_ops=ops,
                    checks=checks, logits=z)

    def run_hm(self, frames, fmax, ub="meta", order="w2", incremental=True):
        """Hidden-major certified head (G0 iteration 1+2).

        Hidden units are computed exactly one at a time in an offline (weights-only) order; every
        unprocessed unit is boxed in [0, U_j] where U_j = relu_rq(B1_j + sum_f xmax_f*Pos_jf) ('meta',
        per-frame max metadata), relu_rq(B1_j + sum_f max(wmax_jf,0)*sum_f) ('sum') or 127 ('static').
        Pairwise lower margins L_km = (b_k-b_m) + sum_j min(D_kmj*lo_j, D_kmj*hi_j) are exact minima over
        the box; with incremental=True only the coordinate that just became known is updated.
        Certify k iff L_km > 0 for all m != k (strict => lowest-index tie rule cannot flip it).
        """
        feat = frames.T.reshape(-1)
        H, K = self.H, self.K
        ops = 0
        if ub == "meta":
            U = relu_rq(self.B1 + (self.Pos * fmax[None, :]).sum(axis=1), self.M1, self.S1)
            ops += H * self.T + 2 * H
        elif ub == "sum":
            s = frames.sum(axis=0)
            U = relu_rq(self.B1 + (np.maximum(self.W1f.max(axis=2), 0) * s[None, :]).sum(axis=1), self.M1, self.S1)
            ops += H * self.T + self.T * self.C + 2 * H
        elif ub == "static":
            U = relu_rq(self.B1 + (self.Pos * 127).sum(axis=1), self.M1, self.S1)  # offline constant
        else:
            raise ValueError(ub)
        if order == "w2":
            ordr = self._w2_order
        else:
            ordr = list(range(H))
        lo = np.zeros(H, dtype=np.int64)
        hi = U.copy()
        pairs = [(k, m) for k in range(K) for m in range(K) if k != m]
        Dm = np.array([self.W2[k] - self.W2[m] for k, m in pairs])  # (P,H)
        L = np.array([self.B2[k] - self.B2[m] for k, m in pairs]) + np.minimum(Dm * lo, Dm * hi).sum(axis=1)
        ops += 2 * len(pairs) * H
        macs = 0
        for step, j in enumerate(ordr, 1):
            h = int(relu_rq(np.array([self.B1[j] + self.W1[j] @ feat]), self.M1, self.S1)[0])
            macs += self.W1.shape[1]
            if incremental:
                L = L - np.minimum(Dm[:, j] * lo[j], Dm[:, j] * hi[j]) + Dm[:, j] * h
                ops += 2 * len(pairs)
            lo[j] = hi[j] = h
            if not incremental:
                L = np.array([self.B2[k] - self.B2[m] for k, m in pairs]) + np.minimum(Dm * lo, Dm * hi).sum(axis=1)
                ops += 2 * len(pairs) * H
            if step == H:
                break
            ops += len(pairs)
            for k in range(K):
                if all(L[p] > 0 for p, (a, _) in enumerate(pairs) if a == k):
                    return dict(cls=k, certified=True, frames_done=step, macs=macs, bound_ops=ops, checks=step,
                                logits=None)
        z = self.B2 + self.W2 @ lo
        macs += K * H
        return dict(cls=int(np.argmax(z)), certified=False, frames_done=H, macs=macs, bound_ops=ops, checks=H,
                    logits=z)

    def run_hm_class(self, frames, fmax):
        """Hidden-major certificate with per-class logit intervals (O(K) per step instead of O(K^2)).

        zl_k = B2_k + sum_j min(W2_kj*lo_j, W2_kj*hi_j), zu_k likewise with max; certify k iff
        zl_k > zu_m for all m != k (sound: z_k >= zl_k > zu_m >= z_m). Looser than pairwise margins
        because it ignores that z_k and z_m share the same h.
        """
        feat = frames.T.reshape(-1)
        H, K = self.H, self.K
        U = relu_rq(self.B1 + (self.Pos * fmax[None, :]).sum(axis=1), self.M1, self.S1)
        ops = H * self.T + 2 * H
        lo = np.zeros(H, dtype=np.int64)
        hi = U.copy()
        zl = self.B2 + np.minimum(self.W2 * lo, self.W2 * hi).sum(axis=1)
        zu = self.B2 + np.maximum(self.W2 * lo, self.W2 * hi).sum(axis=1)
        ops += 4 * K * H
        macs = 0
        for step, j in enumerate(self._w2_order, 1):
            h = int(relu_rq(np.array([self.B1[j] + self.W1[j] @ feat]), self.M1, self.S1)[0])
            macs += self.W1.shape[1]
            w = self.W2[:, j]
            zl = zl - np.minimum(w * lo[j], w * hi[j]) + w * h
            zu = zu - np.maximum(w * lo[j], w * hi[j]) + w * h
            ops += 4 * K
            lo[j] = hi[j] = h
            if step == H:
                break
            ops += 2 * K
            k = int(np.argmax(zl))
            if all(zl[k] > zu[m] for m in range(K) if m != k):
                return dict(cls=k, certified=True, frames_done=step, macs=macs, bound_ops=ops, checks=step,
                            logits=None)
        z = self.B2 + self.W2 @ lo
        macs += K * H
        return dict(cls=int(np.argmax(z)), certified=False, frames_done=H, macs=macs, bound_ops=ops, checks=H,
                    logits=z)

    @property
    def _w2_order(self):
        infl = np.abs(self.W2).max(axis=0)
        return list(np.argsort(-infl, kind="stable"))

    def _certify(self, hl, hu):
        # candidate = class with best midpoint score; only candidate is tested (K-1 comparisons)
        mid = self.B2 + self.W2 @ ((hl + hu) // 2)
        k = int(np.argmax(mid))
        cost = self.K * self.H
        if self.test == "class":
            zl = self.B2 + np.minimum(self.W2 * hl, self.W2 * hu).sum(axis=1)
            zu = self.B2 + np.maximum(self.W2 * hl, self.W2 * hu).sum(axis=1)
            cost += 4 * self.K * self.H
            ok = all((zl[k] > zu[j]) if j > k else (zl[k] >= zu[j] + 1) for j in range(self.K) if j != k)
            # strict for every competitor; '>= +1' == '>' for integers, kept explicit for ties
            return (k if ok else None), cost
        ok = True
        for j in range(self.K):
            if j == k:
                continue
            d = self.D[(k, j)]
            lowm = (self.B2[k] - self.B2[j]) + np.minimum(d * hl, d * hu).sum()
            cost += 2 * self.H
            if not (lowm > 0):  # strict: a tie could flip argmax under lowest-index rule
                ok = False
                break
        return (k if ok else None), cost
