"""G5 (E24-E26, E15): full-stream script generator for fv2_seq (hardware streaming state + engine2).

  python gen_stream.py <outdir> <P> <model.json> <stream.npy|random> --hop=H --W=W --hops=N
                       [--epoch-at=E] [--reset-at=R] [--errors] [--small-ring=r:C] [--seed=5]

The script plays the CPU: configuration writes, input-sample writes into the input ring, commands, and checks.
Expected values: for every hop, Oracle.window() (FULL recomputation of the window, no reuse) gives the last-layer
frames (the reused nodes), and for flat heads the hidden layer and logits. Expected error causes come from Mirror, a
reference model of the sequencer's ring rules on unbounded integers (the RTL uses W-bit modular indices).
Script lines:  G a d (config write) | W a d (memory write) | C op id arg cause (command, expected error cause)
               | K a d (check memory word) | R (reset pulse) | M tag (marker: tb prints cycles since last marker)
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(V2, "reference"))
sys.path.insert(0, os.path.join(V2, "verify", "feed2"))
from oracle import Oracle  # noqa: E402
import gen_jobs as gj  # noqa: E402   (pack, Mem.weights/put layout helpers)

EPOCH, INPUT, RUN, RELEASE = 0, 1, 2, 3
K_CONV, K_DRING, K_DBUF = 0, 1, 2
NR, NL = 5, 8


class Mirror:
    """Sequencer ring semantics on unbounded integers (reference for expected error causes)."""

    def __init__(self, rings, layers):
        self.rings, self.layers, self.inited, self.err = rings, layers, False, 0

    def epoch(self):
        self.st = [dict(hi=-1, rd=0) for _ in self.rings]
        self.inited, self.err = True, 0

    def input(self, r, cnt):
        if self.err:
            return self.err
        if not self.inited:
            self.err = 5
            return 5
        C = self.rings[r]["C"]
        if cnt > C or not (self.st[r]["hi"] + cnt - self.st[r]["rd"] < C):
            self.err = 2
            return 2
        self.st[r]["hi"] += cnt
        return 0

    def run(self, e, n_end=None):
        if self.err:
            return self.err
        if not self.inited:
            self.err = 5
            return 5
        L = self.layers[e]
        ri, ro = L["in"], L["out"]
        Ci, fbi = self.rings[ri]["C"], self.rings[ri]["fb"]
        if L["kind"] == K_CONV:
            Co, fbo = self.rings[ro]["C"], self.rings[ro]["fb"]
            n = self.st[ro]["hi"] + 1
            if n_end < n:
                self.err = 5
                return 5
            while n < n_end:
                a = n * L["s"] + L["s"] - L["k"]
                last = a + L["k"] - 1
                hi = self.st[ri]["hi"]
                if hi - last < 0 or not (hi - a < Ci):
                    self.err = 1
                elif not (n - self.st[ro]["rd"] < Co):
                    self.err = 2
                elif ((a % Ci) * fbi) % 4 or ((n % Co) * fbo) % 4:
                    self.err = 3
                elif L.get("engine_err"):
                    self.err = 4
                if self.err:
                    return self.err
                self.st[ro]["hi"] = n
                self.st[ri]["rd"] = a + L["s"]
                n += 1
            return 0
        if L["kind"] == K_DRING:
            hi = self.st[ri]["hi"]
            a = hi - L["k"] + 1
            if not (L["k"] - 1 < Ci):
                self.err = 1
            elif ((a % Ci) * fbi) % 4:
                self.err = 3
            if self.err:
                return self.err
            self.st[ri]["rd"] = a + L["s"]
            return 0
        if L.get("engine_err"):
            self.err = 4
            return 4
        return 0

    def release(self, r, idx):
        if self.err:
            return self.err
        self.st[r]["rd"] = idx
        return 0


def main():
    out, P, mpath, spath = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
    opt = {a.split("=")[0][2:]: a.split("=")[1] if "=" in a else "1" for a in sys.argv[5:] if a.startswith("--")}
    hop, W, hops = int(opt["hop"]), int(opt["W"]), int(opt["hops"])
    epoch_at = int(opt.get("epoch-at", -1))
    reset_at = int(opt.get("reset-at", -1))
    os.makedirs(out, exist_ok=True)
    model = json.load(open(mpath))
    convs = model["convs"]
    S = int(np.prod([c["s"] for c in convs]))
    T = model["arch"]["window"] // S
    assert hop % S == 0
    flat = model["fc1"].get("input") != "frame_sum"
    mem = gj.Mem(P)
    MW = 1 << W

    # ---- weights, biases ----
    layers = []
    cin = 1
    for c in convs:
        Wt = np.array(c["weight"], dtype=np.int64)
        cout, _, k = Wt.shape
        Wv = np.transpose(Wt[:, :, ::-1], (0, 2, 1)).reshape(cout, k * cin)
        a, ast = mem.weights(np.array([gj.pack(r) for r in Wv], dtype=np.int64))
        b = mem.put([int(v) for v in c["bias"]])
        layers.append(dict(kind=K_CONV, k=k, s=c["s"], cout=cout, g=k * cin // 4, w=a, a_s=ast, bias=b, M=c["M"],
                           sh=c["shift"], relu=1, rq=1))
        cin = cout
    # ---- rings: C_l = new_l + k_{l+1} - s_{l+1} (planner, ADR-0020); last ring holds the T head frames ----
    cum, ccap, new = 1, [], [hop]
    for c in convs:
        cum *= c["s"]
        new.append(hop // cum)
    for l in range(len(convs) + 1):
        if l < len(convs):
            C = new[l] + convs[l]["k"] - convs[l]["s"]
        else:
            C = T
        fb = 1 if l == 0 else convs[l - 1]["cout"]
        while (C * fb) % 4:
            C += 1
        ccap.append(C)
    small = opt.get("small-ring")
    rings = []
    for l, C in enumerate(ccap):
        fb = 1 if l == 0 else convs[l - 1]["cout"]
        rings.append(dict(C=C, fb=fb, base=mem.alloc(C * fb // 4)))
    rings.append(dict(C=4, fb=4, base=mem.alloc(4)))          # ring 4: scratch ring for the ALIGN test
    for i, L in enumerate(layers):
        L["in"], L["out"] = i, i + 1
    hbuf = mem.alloc(4)
    lbuf = mem.alloc(16)
    if flat:
        W1 = np.array(model["fc1"]["weight"], dtype=np.int64)
        a1, as1 = mem.weights(np.array([gj.pack(r) for r in W1], dtype=np.int64))
        b1 = mem.put([int(v) for v in model["fc1"]["bias"]])
        layers.append(dict(kind=K_DRING, k=T, s=hop // S, cout=len(W1), g=W1.shape[1] // 4, w=a1, a_s=as1, bias=b1,
                           M=model["fc1"]["M"], sh=model["fc1"]["shift"], relu=1, rq=1, **{"in": len(convs), "out": 0},
                           outbuf=hbuf))
    else:
        layers.append(dict(kind=3))
    W2 = np.array(model["fc2"]["weight"], dtype=np.int64)
    a2, as2 = mem.weights(np.array([gj.pack(r) for r in W2], dtype=np.int64))
    b2 = mem.put([int(v) for v in model["fc2"]["bias"]])
    layers.append(dict(kind=K_DBUF, k=0, s=0, cout=len(W2), g=W2.shape[1] // 4, w=a2, a_s=as2, bias=b2, M=0, sh=0,
                       relu=0, rq=0, inbuf=hbuf, outbuf=lbuf, **{"in": 0, "out": 0}))
    # e5: ALIGN test entry (k=6, s=2 on the byte-frame input ring -> odd positions start at a byte offset of 2)
    layers.append(dict(kind=K_CONV, k=6, s=2, cout=4, g=2, w=layers[0]["w"], a_s=layers[0]["a_s"], bias=layers[0]["bias"],
                       M=1, sh=1, relu=1, rq=1, **{"in": 0, "out": 4}))
    # e6: ENGINE error test entry (DENSE_BUF writing over its own input -> engine OVERLAP)
    layers.append(dict(kind=K_DBUF, k=0, s=0, cout=4, g=1, w=a2, a_s=as2, bias=b2, M=0, sh=0, relu=0, rq=0,
                       inbuf=hbuf, outbuf=hbuf, engine_err=True, **{"in": 0, "out": 0}))
    while len(layers) < NL:
        layers.append(dict(kind=3))
    e_fc1, e_fc2, e_align, e_engerr = len(convs), len(convs) + 1, len(convs) + 2, len(convs) + 3

    lines = []

    def cfg(rings_cfg):
        for r, R in enumerate(rings_cfg):
            lines.append(f"G {r * 4 + 0} {R['base']}")
            lines.append(f"G {r * 4 + 1} {R['C']}")
            lines.append(f"G {r * 4 + 2} {R['fb']}")
        for e, L in enumerate(layers):
            if L["kind"] == 3:
                continue
            base = 0x40 + e * 8
            lines.append(f"G {base} {L['kind'] | L['in'] << 2 | L['out'] << 5 | L['relu'] << 8 | L['rq'] << 9}")
            lines.append(f"G {base + 1} {L['k'] | L['s'] << 16}")
            lines.append(f"G {base + 2} {L['cout'] | L['g'] << 16}")
            lines.append(f"G {base + 3} {L['w']}")
            lines.append(f"G {base + 4} {L['a_s']}")
            lines.append(f"G {base + 5} {L['bias']}")
            lines.append(f"G {base + 6} {(L['M'] & 0xFFFF) | L['sh'] << 16}")
            lines.append(f"G {base + 7} {L.get('outbuf', 0) | L.get('inbuf', 0) << 16}")

    mir = Mirror(rings, layers)

    def cmd(op, idx, arg, true_arg=None):
        if op == EPOCH:
            mir.epoch()
            exp = 0
        elif op == INPUT:
            exp = mir.input(idx, arg)
        elif op == RUN:
            exp = mir.run(idx, true_arg)
        else:
            exp = mir.release(idx, true_arg)
        lines.append(f"C {op} {idx} {arg % MW} {exp}")
        return exp

    rng = np.random.default_rng(int(opt.get("seed", 5)))          # --seed (G7 E33 campaign); 5 = the G5 sets
    if spath == "random":
        base_x = rng.integers(-60, 61, hops * hop + 4096).astype(np.int64)
    else:
        base_x = np.load(spath).astype(np.int64)
    oracle = Oracle(model)
    stats = dict(hops_checked=0, frames_words=0, logit_words=0, epochs=0, resets=0)

    def run_epoch(x, nh, tag):
        """Stream x from index 0 for nh hops, checking every hop against the full oracle."""
        stats["epochs"] += 1
        cmd(EPOCH, 0, 0)
        for h in range(nh):
            t0 = h * hop
            t_end = t0 + hop - 1
            seg = x[t0:t0 + hop]
            R0 = rings[0]
            for j in range(0, hop, 4):
                slot = (t0 + j) % R0["C"]
                lines.append(f"W {R0['base'] + slot // 4} {gj.pack(seg[j:j + 4])[0]}")
            lines.append(f"M {tag}_in{h}")
            cmd(INPUT, 0, hop)
            cum = 1
            for e, c in enumerate(convs):
                cum *= c["s"]
                n_end = (t_end + 1) // cum
                cmd(RUN, e, n_end, n_end)
            N = (t_end + 1) // S
            ref = oracle.window(x[:t_end + 1], t_end)
            if flat:
                cmd(RUN, e_fc1, 0)
                cmd(RUN, e_fc2, 0)
            lines.append(f"M {tag}_hop{h}")
            # checks: the T last-layer frames at their ring slots, hidden and logits
            RL = rings[len(convs)]
            fr = ref["frames"]                         # (C, T)
            for f in range(T):
                idx = N - T + f
                words = gj.pack(fr[:, f])
                slot = idx % RL["C"]
                for q, wd in enumerate(words):
                    lines.append(f"K {RL['base'] + slot * RL['fb'] // 4 + q} {wd}")
                    stats["frames_words"] += 1
            if flat:
                for q, wd in enumerate(gj.pack(ref["hidden"])):
                    lines.append(f"K {hbuf + q} {wd}")
                for q, z in enumerate(ref["logits"]):
                    lines.append(f"K {lbuf + q} {int(z) & 0xFFFFFFFF}")
                    stats["logit_words"] += 1
            else:
                cmd(RELEASE, len(convs), N - T + hop // S, N - T + hop // S)
            stats["hops_checked"] += 1

    # ---- scenario ----
    cfg(rings)
    if "errors" in opt:                                   # command before any EPOCH -> BADCMD
        cmd(RUN, 0, 1, 1)
    first = hops if epoch_at < 0 else epoch_at
    run_epoch(base_x, first, "A")
    if epoch_at >= 0:                                     # discontinuity: new epoch, new data from index 0
        run_epoch(base_x[hop * 7 + 3:], hops - epoch_at, "B")
    if reset_at >= 0:                                     # hardware reset: config lost, reconfigure + EPOCH
        lines.append("R")
        stats["resets"] += 1
        mir = Mirror(rings, layers)
        cfg(rings)
        run_epoch(base_x[hop * 3 + 1:], reset_at, "C")
    if small:                                             # undersized ring: the checks must stop the stream
        r, C = map(int, small.split(":"))
        bad = [dict(R) for R in rings]
        bad[r]["C"] = C
        cfg(bad)
        mir = Mirror(bad, layers)
        mir.epoch()
        lines.append(f"C {EPOCH} 0 0 0")
        x = base_x
        for h in range(hops):
            t0, t_end = h * hop, h * hop + hop - 1
            for j in range(0, hop, 4):
                lines.append(f"W {bad[0]['base'] + ((t0 + j) % bad[0]['C']) // 4} {gj.pack(x[t0 + j:t0 + j + 4])[0]}")
            e1 = cmd(INPUT, 0, hop)
            cum, e = 1, 0
            for li, c in enumerate(convs):
                cum *= c["s"]
                e = e or cmd(RUN, li, (t_end + 1) // cum, (t_end + 1) // cum)
            if e1 or e:
                stats["small_ring_error"] = dict(hop=h, cause=mir.err)
                break
        assert mir.err, "undersized ring was not detected by the mirror"
        cfg(rings)
        mir = Mirror(rings, layers)
    if "errors" in opt:
        mir.inited = True
        hop0 = base_x[:hop]
        R0 = rings[0]
        # STALE: position beyond the produced input
        cmd(EPOCH, 0, 0)
        cmd(INPUT, 0, hop)
        cmd(RUN, 0, hop // convs[0]["s"] + 1, hop // convs[0]["s"] + 1)
        cmd(RUN, 1, 1, 1)                                  # sticky: ignored, cause unchanged
        # OVERWRITE: two hops of input without consuming
        cmd(EPOCH, 0, 0)
        cmd(INPUT, 0, hop)
        cmd(INPUT, 0, hop)
        # OVERWRITE: count > C
        cmd(EPOCH, 0, 0)
        cmd(INPUT, 0, R0["C"] + 1)
        # ALIGN
        cmd(EPOCH, 0, 0)
        cmd(INPUT, 0, hop)
        cmd(RUN, e_align, 2, 2)
        # ENGINE
        cmd(EPOCH, 0, 0)
        cmd(RUN, e_engerr, 0)
        # negative position count -> BADCMD
        cmd(EPOCH, 0, 0)
        cmd(INPUT, 0, hop)
        cmd(RUN, 0, 4, 4)
        cmd(RUN, 0, 2, 2)
        # recovery after errors
        run_epoch(base_x[hop * 11:], 3, "Z")
    open(os.path.join(out, "script.txt"), "w").write("\n".join(lines) + "\nE\n")
    open(os.path.join(out, "mem.hex"), "w").write("\n".join(f"{w:08x}" for w in mem.m) + "\n")
    meta = dict(P=P, model=mpath, stream=spath, hop=hop, W=W, hops=hops, S=S, T=T, rings=rings, flat=flat,
                epoch_at=epoch_at, reset_at=reset_at, script_lines=len(lines), **stats)
    json.dump(meta, open(os.path.join(out, "meta.json"), "w"), indent=1)
    print(json.dumps({k: meta[k] for k in meta if k != "rings"}))


if __name__ == "__main__":
    main()
