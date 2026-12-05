"""G6 (E27-E29): certified-head scripts for fv2_seq (CERT entry + fv2_cert_unit), speech flat model.

  python gen_cert.py <outdir> <P> <scheme 0|1> <model.json> <stream.npy|random> --hop=H --W=W --hops=N
                     [--full-every=K] [--cancel-every=K]

Layout as gen_stream.py; the FC1 entry is CERT (next = FC2 DENSE_BUF). Model tables go through the cert port:
coef/base of the chosen scheme, Pos_jf = sum_c max(0, W1[j, f*C+c]), B1. Per hop the expected output contract (status
0x03) comes from an independent Python implementation of Theorem C on the oracle's frames and hidden values:
U_j = relu(rqnt8(B1_j + sum_f xmax_f*Pos_jf)); a scheme certifies after s consumed units iff its strict test holds.
Every certified class (any s) is asserted equal to the full-recompute oracle class (soundness on real windows).
  class-only hops: certified iff some s in 0..H certifies; then class, no logits; else logits (fallback) checked.
  full hops      : logits always checked; certified flag = the test with all H units exact.
  cancel hops    : RUN is cancelled after a delay; status cancelled, no logits; the next hop must still be exact.
Extra tb lines: X a d (cert table write), S a mask val (status check), Q op id arg delay (cancel), P a tag (print).
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(V2, "reference"))
sys.path.insert(0, os.path.join(V2, "verify", "feed2"))
from oracle import Oracle, relu_rqnt8  # noqa: E402
import gen_jobs as gj  # noqa: E402

SENTINEL = 0xA5A5A5A5
EPOCH, INPUT, RUN = 0, 1, 2
K_CONV, K_DRING, K_DBUF, K_CERT = 0, 1, 2, 3
NL = 8


def cert_trace(h, U, W2, B2, scheme):
    """For s = 0..H: certified class (or None) after s consumed units. Independent of the RTL."""
    K, H = W2.shape
    out = []
    for s in range(H + 1):
        lo = np.array([h[j] if j < s else 0 for j in range(H)], dtype=np.int64)
        hi = np.array([h[j] if j < s else U[j] for j in range(H)], dtype=np.int64)
        cls = None
        for k in range(K - 1, -1, -1):
            ok = True
            for m in range(K):
                if m == k:
                    continue
                if scheme == 0:
                    D = W2[k] - W2[m]
                    L = (B2[k] - B2[m]) + np.minimum(D * lo, D * hi).sum()
                    ok &= L > 0
                else:
                    lok = B2[k] + np.minimum(W2[k] * lo, W2[k] * hi).sum()
                    him = B2[m] + np.maximum(W2[m] * lo, W2[m] * hi).sum()
                    ok &= lok > him
            if ok:
                cls = k
        out.append(cls)
    return out


def main():
    out, P, scheme, mpath, spath = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4], sys.argv[5]
    opt = {a.split("=")[0][2:]: a.split("=")[1] for a in sys.argv[6:] if a.startswith("--") and "=" in a}
    hop, W, hops = int(opt["hop"]), int(opt["W"]), int(opt["hops"])
    full_every, cancel_every = int(opt.get("full-every", 5)), int(opt.get("cancel-every", 7))
    plain_every = int(opt.get("plain-every", 0))      # >0: every k-th hop runs the plain head (DENSE_RING + FC2, no cert)
    os.makedirs(out, exist_ok=True)
    model = json.load(open(mpath))
    convs = model["convs"]
    S = int(np.prod([c["s"] for c in convs]))
    T = model["arch"]["window"] // S
    C = convs[-1]["cout"]
    mem = gj.Mem(P)
    MW = 1 << W
    layers = []
    cin = 1
    for c in convs:
        Wt = np.array(c["weight"], dtype=np.int64)
        cout, _, k = Wt.shape
        Wv = np.transpose(Wt[:, :, ::-1], (0, 2, 1)).reshape(cout, k * cin)
        a, ast = mem.weights(np.array([gj.pack(r) for r in Wv], dtype=np.int64))
        b = mem.put([int(v) for v in c["bias"]])
        layers.append(dict(kind=K_CONV, k=k, s=c["s"], cout=cout, g=k * cin // 4, w=a, a_s=ast, bias=b, M=c["M"],
                           sh=c["shift"], relu=1, rq=1, mode=0, nxt=0))
        cin = cout
    caps, cum, new = [], 1, [hop]
    for c in convs:
        cum *= c["s"]
        new.append(hop // cum)
    for l in range(len(convs) + 1):
        Cc = new[l] + convs[l]["k"] - convs[l]["s"] if l < len(convs) else T
        fb = 1 if l == 0 else convs[l - 1]["cout"]
        while (Cc * fb) % 4:
            Cc += 1
        caps.append(Cc)
    rings = []
    for l, Cc in enumerate(caps):
        fb = 1 if l == 0 else convs[l - 1]["cout"]
        rings.append(dict(C=Cc, fb=fb, base=mem.alloc(Cc * fb // 4)))
    rings.append(dict(C=4, fb=4, base=mem.alloc(4)))
    for i, L in enumerate(layers):
        L["in"], L["out"] = i, i + 1
    hbuf, lbuf = mem.alloc(4), mem.alloc(16)
    W1 = np.array(model["fc1"]["weight"], dtype=np.int64)
    B1 = np.array(model["fc1"]["bias"], dtype=np.int64)
    W2 = np.array(model["fc2"]["weight"], dtype=np.int64)
    B2 = np.array(model["fc2"]["bias"], dtype=np.int64)
    H, K = W1.shape[0], W2.shape[0]
    a1, as1 = mem.weights(np.array([gj.pack(r) for r in W1], dtype=np.int64))
    b1 = mem.put([int(v) for v in B1])
    e_fc1, e_fc2 = len(convs), len(convs) + 1
    layers.append(dict(kind=K_CERT, k=T, s=hop // S, cout=H, g=W1.shape[1] // 4, w=a1, a_s=as1, bias=b1,
                       M=model["fc1"]["M"], sh=model["fc1"]["shift"], relu=1, rq=1, outbuf=hbuf, mode=1, nxt=e_fc2,
                       **{"in": len(convs), "out": 0}))
    a2, as2 = mem.weights(np.array([gj.pack(r) for r in W2], dtype=np.int64))
    b2 = mem.put([int(v) for v in B2])
    layers.append(dict(kind=K_DBUF, k=0, s=0, cout=K, g=H // 4, w=a2, a_s=as2, bias=b2, M=0, sh=0, relu=0, rq=0,
                       inbuf=hbuf, outbuf=lbuf, mode=0, nxt=0, **{"in": 0, "out": 0}))
    Pos = np.clip(W1.reshape(H, T, C), 0, None).sum(axis=2)          # (H, T)
    lines = []

    def cfg(mode):
        for r, R in enumerate(rings):
            lines.extend([f"G {r * 4} {R['base']}", f"G {r * 4 + 1} {R['C']}", f"G {r * 4 + 2} {R['fb']}"])
        for e, L in enumerate(layers):
            base = 0x40 + e * 8
            md = mode if L["kind"] == K_CERT else 0
            lines.append(f"G {base} {L['kind'] | L['in'] << 2 | L['out'] << 5 | L['relu'] << 8 | L['rq'] << 9 | md << 10 | L['nxt'] << 11}")
            lines.append(f"G {base + 1} {L['k'] | L['s'] << 16}")
            lines.append(f"G {base + 2} {L['cout'] | L['g'] << 16}")
            lines.append(f"G {base + 3} {L['w']}")
            lines.append(f"G {base + 4} {L['a_s']}")
            lines.append(f"G {base + 5} {L['bias']}")
            lines.append(f"G {base + 6} {(L['M'] & 0xFFFF) | L['sh'] << 16}")
            lines.append(f"G {base + 7} {L.get('outbuf', 0) | L.get('inbuf', 0) << 16}")

    def X(sel, row, j, d):
        lines.append(f"X {sel << 14 | row << 7 | j} {int(d) & 0xFFFFFFFF}")

    # model tables
    if scheme == 0:
        p = 0
        for k in range(K):
            for m in range(K):
                if m == k:
                    continue
                X(1, p, 0, B2[k] - B2[m])
                for j in range(H):
                    X(0, p, j, W2[k, j] - W2[m, j])
                p += 1
    else:
        for k in range(K):
            X(1, k, 0, B2[k])
            for j in range(H):
                X(0, k, j, W2[k, j])
    for j in range(H):
        X(3, j, 0, B1[j])
        for f in range(T):
            X(2, j, f, Pos[j, f])
    cfg(1)
    lines.append(f"C {EPOCH} 0 0 0")
    x = np.random.default_rng(5).integers(-60, 61, hops * hop + 64).astype(np.int64) if spath == "random" \
        else np.load(spath).astype(np.int64)
    oracle = Oracle(model)
    stats = dict(hops=0, class_hops=0, full_hops=0, cancel_hops=0, certified=0, fallback=0, first_cert_steps=[],
                 cert_unsound=0)
    mode = 1
    for h in range(hops):
        t0, t_end = h * hop, h * hop + hop - 1
        for j in range(0, hop, 4):
            lines.append(f"W {rings[0]['base'] + ((t0 + j) % rings[0]['C']) // 4} {gj.pack(x[t0 + j:t0 + j + 4])[0]}")
        lines.append(f"C {INPUT} 0 {hop} 0")
        cum = 1
        for e, c in enumerate(convs):
            cum *= c["s"]
            lines.append(f"C {RUN} {e} {((t_end + 1) // cum) % MW} 0")
        ref = oracle.window(x[:t_end + 1], t_end)
        fr = ref["frames"]                                  # (C, T)
        xmax = fr.max(axis=0)
        U = np.array([relu_rqnt8(int(B1[j] + (xmax * Pos[j]).sum()), model["fc1"]["M"], model["fc1"]["shift"]) for j in range(H)])
        hid = np.array(ref["hidden"], dtype=np.int64)
        assert (hid <= U).all() and (hid >= 0).all(), "Lemma 1 violated on a real window"
        tr = cert_trace(hid, U, W2, B2, scheme)
        for s, cl in enumerate(tr):
            if cl is not None and cl != ref["cls"]:
                stats["cert_unsound"] += 1
        assert stats["cert_unsound"] == 0, "unsound certificate in the reference"
        want_mode = 0 if (h % full_every == full_every - 1) else 1
        if want_mode != mode:
            mode = want_mode
            L = layers[e_fc1]
            lines.append(f"G {0x40 + e_fc1 * 8} {L['kind'] | L['in'] << 2 | L['out'] << 5 | L['relu'] << 8 | L['rq'] << 9 | mode << 10 | L['nxt'] << 11}")
        cancel = (h % cancel_every == cancel_every - 1) and mode == 1
        stats["hops"] += 1
        L = layers[e_fc1]
        if plain_every and h % plain_every == plain_every - 2:
            # plain head: same FC1 as DENSE_RING, then FC2 (the always-full policy without any bound work)
            lines.append(f"G {0x40 + e_fc1 * 8} {K_DRING | L['in'] << 2 | L['out'] << 5 | L['relu'] << 8 | L['rq'] << 9}")
            lines.append(f"M pre{h}")
            lines.append(f"C {RUN} {e_fc1} 0 0")
            lines.append(f"C {RUN} {e_fc2} 0 0")
            lines.append(f"M plain{h}")
            lines.append(f"G {0x40 + e_fc1 * 8} {L['kind'] | L['in'] << 2 | L['out'] << 5 | L['relu'] << 8 | L['rq'] << 9 | mode << 10 | L['nxt'] << 11}")
            for q, wd in enumerate(gj.pack(ref["hidden"])):
                lines.append(f"K {hbuf + q} {wd}")
            for q, z in enumerate(ref["logits"]):
                lines.append(f"K {lbuf + q} {int(z) & 0xFFFFFFFF}")
            stats.setdefault("plain_hops", 0)
            stats["plain_hops"] += 1
            continue
        if cancel:
            delay = [50, 300, 700, 1000, 1200][h % 5]
            lines.append(f"Q {RUN} {e_fc1} 0 {delay}")
            lines.append(f"S 3 {0x13} {0x13}")                # valid, mode 1, cancelled
            lines.append(f"P 3 cancel{h}")
            stats["cancel_hops"] += 1
            continue
        first = next((s for s, cl in enumerate(tr) if cl is not None), None)
        # abort check (E29): in class-only mode an early certificate must stop FC1. The hidden buffer is filled with
        # a sentinel first; FC1 writes one packed word per 4 units, so if the certificate comes at step `first` with
        # at least two whole words still to go (first // 4 + 2 < H / 4), the last word must still hold the sentinel.
        abort_chk = mode == 1 and first is not None and first // 4 + 2 < H // 4
        if abort_chk:
            for q in range(H // 4):
                lines.append(f"W {hbuf + q} {SENTINEL}")
        lines.append(f"M pre{h}")
        lines.append(f"C {RUN} {e_fc1} 0 0")
        lines.append(f"M {'cls' if mode == 1 else 'full'}{h}")
        lines.append(f"P 3 hop{h}")
        lines.append(f"V hop{h}")
        if abort_chk:
            lines.append(f"K {hbuf + H // 4 - 1} {SENTINEL}")
            stats.setdefault("abort_checks", 0)
            stats["abort_checks"] += 1
        if mode == 1:
            stats["class_hops"] += 1
            if first is not None:
                stats["certified"] += 1
                stats["first_cert_steps"].append(first)
                # valid, mode, certified, not cancelled, no contract err, no logits, class
                lines.append(f"S 3 {0x77 | 0xF00} {0x7 | ref['cls'] << 8}")
            else:
                stats["fallback"] += 1
                lines.append(f"S 3 {0x77} {0x43}")             # valid, mode 1, logits valid
        else:
            stats["full_hops"] += 1
            fin = tr[H]
            exp = 0x41 | (0x4 | fin << 8 if fin is not None else 0)
            lines.append(f"S 3 {0x77 | 0xF00} {exp}")
        if mode == 0 or first is None:
            for q, wd in enumerate(gj.pack(ref["hidden"])):
                lines.append(f"K {hbuf + q} {wd}")
            for q, z in enumerate(ref["logits"]):
                lines.append(f"K {lbuf + q} {int(z) & 0xFFFFFFFF}")
        # the reused nodes must stay exact after any certified / cancelled head
        RL = rings[len(convs)]
        N = (t_end + 1) // S
        for f in range(T):
            idx = N - T + f
            for q, wd in enumerate(gj.pack(fr[:, f])):
                lines.append(f"K {RL['base'] + (idx % RL['C']) * RL['fb'] // 4 + q} {wd}")
    open(os.path.join(out, "script.txt"), "w").write("\n".join(lines) + "\nE\n")
    open(os.path.join(out, "mem.hex"), "w").write("\n".join(f"{w:08x}" for w in mem.m) + "\n")
    st = dict(stats)
    fc = st.pop("first_cert_steps")
    st.update(scheme=scheme, P=P, hop=hop, H=H, K=K, T=T, certify_rate=st["certified"] / max(1, st["class_hops"]),
              first_cert_steps_mean=float(np.mean(fc)) if fc else None, first_cert_steps_hist=np.bincount(fc, minlength=H + 1).tolist() if fc else [])
    json.dump(st, open(os.path.join(out, "meta.json"), "w"), indent=1)
    print(json.dumps(st))


if __name__ == "__main__":
    main()
