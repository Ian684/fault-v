"""G4 (E21/E22/E23): job generator for fv2_dot_engine2 (D1: P=1, D2: P=4). Expected values are computed here, independently
of the RTL, from the numeric contract (spec/numeric_contract.md) with reference/oracle.py's rqnt8 / relu_rqnt8.

  python gen_jobs.py <outdir> <P> <model.json> <stream.npy|random> [--extremes]

Real-model jobs: for one hop (128 samples) of a stream, every new position of every conv layer, then fc1 and fc2, each
as one descriptor per position (M = Cout, bias table, rq + ReLU, packed int8 out; fc2 raw int32). Layer inputs are the
expected int8 activations of the previous layer, laid out time-major with channels inner, so the jobs chain exactly as
the streaming schedule does. The final class is cross-checked against Oracle.window() for the same window end.
Extremes (E22): requant sweep via the bias table (G=1, zero weights): ties at +-0.5 LSB, clamp edges, sh 0/1/31, large
and negative M; saturating products (+-128 x +-128, 127 x -128) with G = 1024 (|acc| = 2^26); raw and ReLU-off variants.
Outputs: mem.hex (MEM_WORDS words), jobs.txt (one descriptor per line), expect.txt ("job addr word" lines), meta.json.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(V2, "reference"))
from oracle import Oracle, relu_rqnt8, rqnt8  # noqa: E402

AW = 14
MEM_WORDS = 1 << AW
HOP = 128   # overridden by --hop; frozen hops: speech primary 256 (ADR-0011), fault9 pilot 128


def pack(vals):
    v = np.asarray(vals, dtype=np.int64)
    assert len(v) % 4 == 0
    b = (v & 0xFF).reshape(-1, 4)
    return [int(x[0] | (x[1] << 8) | (x[2] << 16) | (x[3] << 24)) for x in b]


class Mem:
    def __init__(self, P):
        self.P = P
        self.m = [0] * MEM_WORDS
        self.top = 0
        self.jobs, self.expect = [], []

    def alloc(self, words, align=4):
        self.top = (self.top + align - 1) // align * align
        a = self.top
        self.top += words
        assert self.top <= MEM_WORDS, "memory image too small"
        return a

    def put(self, words, align=4):
        a = self.alloc(len(words), align)
        self.m[a:a + len(words)] = [w & 0xFFFFFFFF for w in words]
        return a

    def weights(self, W):
        """W: (Cout, G) words. P=1: row-major, a_stride=G. P=4: lane-interleaved, a_stride=4G."""
        cout, G = W.shape
        if self.P == 1:
            return self.put([int(x) for x in W.reshape(-1)]), G
        ng = (cout + 3) // 4
        Wp = np.zeros((ng * 4, G), dtype=np.int64)
        Wp[:cout] = W
        out = []
        for g in range(ng):
            for i in range(G):
                out += [int(Wp[g * 4 + k, i]) for k in range(4)]
        return self.put(out), 4 * G

    def job(self, a_base, a_stride, b_base, G, M, bias_base, rq, relu, rq_m, rq_sh, exp_vals, bias_tbl=1, bias=0,
            b_stride=0):
        if rq:
            exp_words = pack(list(exp_vals) + [0] * (-len(exp_vals) % 4))
        else:
            exp_words = [int(v) & 0xFFFFFFFF for v in exp_vals]
        dst = self.alloc(len(exp_words))
        j = len(self.jobs)
        self.jobs.append([a_base, b_base, dst, a_stride, b_stride, bias_base, G, M, bias & 0xFFFFFFFF, bias_tbl,
                          rq, relu, rq_m & 0xFFFF, rq_sh])
        for k, w in enumerate(exp_words):
            self.expect.append((j, dst + k, w))
        return j


def conv_layer_jobs(mem, c, act_in, cin, n_lo, n_hi):
    """act_in[t, ci] int8 (t >= 0; negative t is zero). Returns act_out[n, co] for n in [0, n_hi)."""
    W = np.array(c["weight"], dtype=np.int64)          # (cout, cin, k), exporter order (tap i -> input n*s+s-1-i)
    b = np.array(c["bias"], dtype=np.int64)
    cout, _, k = W.shape
    s = c["s"]
    # weight vector in time-ascending (j) then channel order: Wv[co, j*cin+ci] = W[co, ci, k-1-j]
    Wv = np.transpose(W[:, :, ::-1], (0, 2, 1)).reshape(cout, k * cin)
    assert (k * cin) % 4 == 0
    G = k * cin // 4
    Wwords = np.array([pack(row) for row in Wv], dtype=np.int64)
    a_base, a_stride = mem.weights(Wwords)
    t_base = mem.put([int(x) for x in b])
    pad = k                                           # leading zero samples so that every window is in range
    T = act_in.shape[0]
    X = np.zeros((pad + T, cin), dtype=np.int64)
    X[pad:] = act_in
    flat = X.reshape(-1)
    flat = np.concatenate([flat, np.zeros(-len(flat) % 4, dtype=np.int64)])
    x_base = mem.put(pack(flat))
    out = np.zeros((n_hi, cout), dtype=np.int64)
    for n in range(n_hi):
        t0 = n * s + s - k                             # first input time of the window
        xs = np.array([X[pad + t] if t >= 0 else np.zeros(cin, dtype=np.int64) for t in range(t0, t0 + k)]).reshape(-1)
        acc = b + Wv @ xs
        out[n] = [relu_rqnt8(int(a), c["M"], c["shift"]) for a in acc]
        if n >= n_lo:
            off = (pad + t0) * cin
            assert off % 4 == 0
            mem.job(a_base, a_stride, x_base + off // 4, G, cout, t_base, 1, 1, c["M"], c["shift"], out[n])
    return out


def model_jobs(mem, model, x):
    """Jobs for the last hop of stream x (len(x) = window end + 1)."""
    act = x.reshape(-1, 1).astype(np.int64)
    cin = 1
    t_end = len(x) - 1
    S = 1
    for c in model["convs"]:
        S *= c["s"]
        n_hi = (t_end + 1) // S
        n_lo = n_hi - max(1, HOP // S)
        act = conv_layer_jobs(mem, c, act, cin, n_lo, n_hi)
        cin = c["cout"]
    a = model["arch"]
    T = a["window"] // S
    frames = act[-T:]                                   # last T frames, frame-major features
    f1, f2 = model["fc1"], model["fc2"]
    feat = frames.sum(axis=0) if f1.get("input") == "frame_sum" else frames.reshape(-1)
    W1 = np.array(f1["weight"], dtype=np.int64)
    if f1.get("input") == "frame_sum":
        # GAP: the frame sum does not fit int8, so the CPU computes fc1 in this architecture (documented limitation);
        # the engine still runs fc2. Expected h from the contract.
        h = np.array([relu_rqnt8(int(v), f1["M"], f1["shift"]) for v in np.array(f1["bias"]) + W1 @ feat])
    else:
        G1 = len(feat) // 4
        w1 = mem.put([w for row in W1 for w in pack(row)]) if mem.P == 1 else None
        if mem.P == 4:
            w1, as1 = mem.weights(np.array([pack(row) for row in W1], dtype=np.int64))
        else:
            as1 = G1
        b1 = mem.put([int(v) for v in f1["bias"]])
        xb = mem.put(pack(feat))
        h = np.array([relu_rqnt8(int(v), f1["M"], f1["shift"]) for v in np.array(f1["bias"]) + W1 @ feat])
        mem.job(w1, as1, xb, G1, len(h), b1, 1, 1, f1["M"], f1["shift"], h)
    W2 = np.array(f2["weight"], dtype=np.int64)
    w2, as2 = mem.weights(np.array([pack(row) for row in W2], dtype=np.int64))
    b2 = mem.put([int(v) for v in f2["bias"]])
    hb = mem.put(pack(h))
    z = np.array(f2["bias"], dtype=np.int64) + W2 @ h
    mem.job(w2, as2, hb, len(h) // 4, len(z), b2, 0, 0, 0, 0, z)
    cls = int(np.argmax(z))
    ref = Oracle(model).window(x, t_end)["cls"]
    assert cls == ref, f"contract re-derivation {cls} != oracle {ref}"
    return cls


def extremes(mem):
    rng = np.random.default_rng(7)
    # requant sweep: acc values via the bias table, zero weights, G=1
    accs = [0, 1, -1, 2, -2, 127, 128, -128, -129, 2**31 - 1, -2**31, 2**26, -2**26]
    for sh, M in [(1, 1), (2, 3), (8, 128), (16, 1), (23, 19166), (31, 32767), (0, 1), (5, -7), (31, -32768)]:
        # exact ties: acc*M = (2q+1) * 2^(sh-1)  -> round half away from zero
        ties = []
        if sh > 0 and M != 0:
            for q in (-3, -2, -1, 0, 1, 2, 3, 100, -100):
                num = (2 * q + 1) << (sh - 1)
                if num % M == 0:
                    ties.append(num // M)
        vals = accs + ties + [int(v) for v in rng.integers(-2**31, 2**31, 64)]
        vals = [v for v in vals if -2**31 <= v < 2**31][:1024]
        z = mem.put([0] * 4)
        x = mem.put([0] * 4)
        if mem.P == 4:
            z = mem.put([0] * 16)
        t = mem.put(vals)
        for relu in (0, 1):
            exp = [relu_rqnt8(v, M, sh) if relu else rqnt8(v, M, sh) for v in vals]
            mem.job(z, 0, x, 1, len(vals), t, 1, relu, M, sh, exp)
        mem.job(z, 0, x, 1, len(vals), t, 0, 0, 0, 0, vals)          # raw pass-through of the bias table
    # saturating products, long accumulation G = 1024; one shared weight array per value, a_stride = 0 (every output
    # channel reads the same row), so all M outputs equal +-2^26-scale values
    G, M = 1024, 8
    wbase, xbase = {}, {}
    for v in (-128, 127):
        row = pack([v] * (4 * G))
        if mem.P == 1:
            wbase[v] = mem.put(row)
        else:                                            # lane-interleaved: 4 identical lanes per word index
            wbase[v] = mem.put([w for w in row for _ in range(4)])
        xbase[v] = mem.put(pack([v] * (4 * G)))
    tb = mem.put([0] * M)
    for wa, xa in [(-128, -128), (127, -128), (-128, 127), (127, 127)]:
        acc = [wa * xa * 4 * G] * M
        mem.job(wbase[wa], 0, xbase[xa], G, M, tb, 0, 0, 0, 0, acc)
        mem.job(wbase[wa], 0, xbase[xa], G, M, tb, 1, 1, 1, 20, [relu_rqnt8(v, 1, 20) for v in acc])
    # scalar-bias mode with a non-multiple-of-4 M (tail lanes / partial pack)
    for M in (1, 2, 3, 5, 7):
        W = np.array(rng.integers(-2**31, 2**31, (M, 3)), dtype=np.int64)
        a, ast = mem.weights(W)
        xw = [int(v) for v in rng.integers(-2**31, 2**31, 3)]
        xb = mem.put(xw)
        xs = np.array([[((w >> (8 * j)) & 0xFF) - (256 if (w >> (8 * j)) & 0x80 else 0) for j in range(4)] for w in xw]).reshape(-1)
        wl = lambda r: np.array([[((int(w) >> (8 * j)) & 0xFF) - (256 if (int(w) >> (8 * j)) & 0x80 else 0) for j in range(4)] for w in r]).reshape(-1)
        acc = [int(-1000 + wl(W[m]) @ xs) for m in range(M)]
        for rq in (0, 1):
            exp = [relu_rqnt8(v, 300, 9) for v in acc] if rq else acc
            mem.job(a, ast, xb, 3, M, 0, rq, rq, 300, 9, exp, bias_tbl=0, bias=-1000)


def main():
    out, P, mpath, spath = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
    os.makedirs(out, exist_ok=True)
    mem = Mem(P)
    global HOP
    for a in sys.argv:
        if a.startswith("--hop="):
            HOP = int(a.split("=")[1])
    meta = dict(P=P, model=mpath, stream=spath, hop=HOP)
    if mpath != "none":
        model = json.load(open(mpath))
        W = model["arch"]["window"]
        if spath == "random":
            x = np.random.default_rng(11).integers(-60, 61, W + 4 * HOP).astype(np.int64)
        else:
            x = np.load(spath).astype(np.int64)[: W + 4 * HOP]
        meta["class"] = model_jobs(mem, model, x)
        meta["model_jobs"] = len(mem.jobs)
    if "--extremes" in sys.argv:
        extremes(mem)
    meta.update(jobs=len(mem.jobs), expect_words=len(mem.expect), mem_top=mem.top)
    open(os.path.join(out, "mem.hex"), "w").write("\n".join(f"{w:08x}" for w in mem.m) + "\n")
    open(os.path.join(out, "jobs.txt"), "w").write(f"{len(mem.jobs)}\n" + "\n".join(" ".join(str(v) for v in j) for j in mem.jobs) + "\n")
    open(os.path.join(out, "expect.txt"), "w").write(f"{len(mem.expect)}\n" + "\n".join(f"{j} {a} {w}" for j, a, w in mem.expect) + "\n")
    json.dump(meta, open(os.path.join(out, "meta.json"), "w"), indent=1)
    print(json.dumps(meta))


if __name__ == "__main__":
    main()
