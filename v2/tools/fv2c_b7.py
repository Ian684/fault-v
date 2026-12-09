"""fv2c_b7: G10 baseline B7 layout (ADR-0025) — firmware-managed exact reuse on the same engine, no hardware rings.

  python fv2c_b7.py <model.json> <outdir> --hop=H [--fw-bytes=2048] [--P=1] [--W=16]   (P/W accepted, P must be 1)

Same weights, biases, packing and budget as tools/fv2c.py; what differs is state management:
  * conv layer l reads a LINEAR buffer buf_l of keep_l + new_l frames (keep_l = k_l - s_l, new_l = frames entering per
    hop): the same capacity as the hardware ring C_l. Each hop the firmware moves the last keep_l frames to the front,
    then the producer writes the new frames after them, so every output frame's receptive field is contiguous.
  * the head input (last conv output) is a linear buffer of T + E frames; frames are appended at position p and the
    newest T - adv frames are moved to the front only when the buffer is full (E = slack from the free budget).
  * every layer is a DENSE_BUF entry (kind 2); the firmware rewrites the entry's buffer word (f7) before each job.
Outputs: fv2_model.h (FV2B7_* constants, job table), dmem.hex, scratch.hex, manifest.json (as fv2c).
"""
import hashlib
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fv2c import CompileError, DMEM_WORDS, K_DBUF, Layout, SCR_WORDS, pack  # noqa: E402


def compile_b7(model, hop, fw_bytes=2048, slack=None):
    convs, checks = model["convs"], []
    cin = 1
    for i, c in enumerate(convs):
        if np.array(c["weight"]).shape != (c["cout"], cin, c["k"]) or not 1 <= c["s"] <= c["k"]:
            raise CompileError(f"conv{i}: unsupported shape/stride")
        if (c["k"] * cin) % 4 or c["cout"] % 4:
            raise CompileError(f"conv{i}: k*Cin and Cout must be multiples of 4")
        cin = c["cout"]
    S = int(np.prod([c["s"] for c in convs]))
    Wn = model["arch"]["window"]
    T = Wn // S
    if Wn % S or hop <= 0 or hop % S or hop > Wn:
        raise CompileError(f"hop {hop} unsupported (multiple of S={S}, <= window)")
    f1, f2 = model["fc1"], model["fc2"]
    gap = f1.get("input") == "frame_sum"
    C = convs[-1]["cout"]
    W1, W2 = np.array(f1["weight"], dtype=np.int64), np.array(f2["weight"], dtype=np.int64)
    H, K = W1.shape[0], W2.shape[0]
    if K > 16 or H % 4:
        raise CompileError("K > 16 or H not a multiple of 4")
    adv = hop // S
    # linear conv-input buffers: frames, frame bytes, keep frames, new frames
    bufs, cum = [], 1
    for l, c in enumerate(convs):
        fb = 1 if l == 0 else convs[l - 1]["cout"]
        new, keep = hop // cum, c["k"] - c["s"]
        if (c["s"] * fb) % 4 or (keep * fb) % 4 or (new * fb) % 4:
            raise CompileError(f"B7 layer {l}: window starts / keep region not word aligned (s*fb={c['s'] * fb}, "
                               f"keep*fb={keep * fb})")
        bufs.append(dict(fb=fb, keep=keep, new=new, frames=keep + new, s=c["s"], k=c["k"]))
        cum *= c["s"]
    dmem_limit = DMEM_WORDS - fw_bytes // 4

    def build(E):
        L = Layout(dmem_limit)
        layers, cin = [], 1
        for i, c in enumerate(convs):
            Wt = np.array(c["weight"], dtype=np.int64)
            cout, _, k = Wt.shape
            Wv = np.transpose(Wt[:, :, ::-1], (0, 2, 1)).reshape(cout, k * cin)    # tap reversal (ADR-0009), as fv2c
            data = [w for r in (pack(r) for r in Wv) for w in r]
            layers.append(dict(g=k * cin // 4, cout=cout, w=L.alloc(f"conv{i}.weight", len(data), data=data),
                               bias=L.alloc(f"conv{i}.bias", cout, data=[int(v) for v in c["bias"]]),
                               M=c["M"], sh=c["shift"], relu=1, rq=1))
            cin = cout
        for l, b in enumerate(bufs):
            b["h"] = L.alloc(f"buf{l}", b["frames"] * b["fb"] // 4)
        head_frames = T + E
        hh = L.alloc("headbuf", head_frames * C // 4)
        hbuf, lbuf = L.alloc("h", H // 4), L.alloc("logits", 16)
        e_fc1 = None
        if not gap:
            data = [w for r in (pack(r) for r in W1) for w in r]
            e_fc1 = len(layers)
            layers.append(dict(g=len(data) // H, cout=H, w=L.alloc("fc1.weight", len(data), data=data),
                               bias=L.alloc("fc1.bias", H, data=[int(v) for v in f1["bias"]]),
                               M=f1["M"], sh=f1["shift"], relu=1, rq=1))
            w1c = b1c = None
        else:
            w1c = L.alloc("fc1.weight_cpu", (H * C + 3) // 4, data=pack(W1.reshape(-1)))
            b1c = L.alloc("fc1.bias_cpu", H, data=[int(v) for v in f1["bias"]])
        data = [w for r in (pack(r) for r in W2) for w in r]
        e_fc2 = len(layers)
        layers.append(dict(g=len(data) // K, cout=K, w=L.alloc("fc2.weight", len(data), data=data),
                           bias=L.alloc("fc2.bias", K, data=[int(v) for v in f2["bias"]]), M=0, sh=0, relu=0, rq=0))
        L.place()
        return L, layers, hh, hbuf, lbuf, e_fc1, e_fc2, w1c, b1c, head_frames

    # largest slack E (head-buffer frames beyond T) that fits; at least adv
    E = slack
    if E is None:
        lo, hi = adv, 4096
        try:
            build(lo)
        except CompileError as e:
            raise CompileError(f"B7: does not fit even with the minimum head slack ({e})")
        while lo < hi:
            mid = (lo + hi + 1) // 2
            try:
                build(mid); lo = mid
            except CompileError:
                hi = mid - 1
        E = lo
    L, layers, hh, hbuf, lbuf, e_fc1, e_fc2, w1c, b1c, head_frames = build(E)
    A = lambda h: L.addr[h]
    for Ly in layers:
        Ly["w"], Ly["bias"] = A(Ly["w"]), A(Ly["bias"])
    for b in bufs:
        b["base"] = A(b["h"])
    hh, hbuf, lbuf = A(hh), A(hbuf), A(lbuf)
    # entry config (DENSE_BUF); f7 (buffers) of conv/FC1 entries is rewritten per job
    cfg = []
    for e, Ly in enumerate(layers):
        b = 0x40 + e * 8
        f7 = (lbuf | hbuf << 16) if e == e_fc2 else (hbuf if e == e_fc1 else 0)
        cfg += [(b, K_DBUF | Ly["relu"] << 8 | Ly["rq"] << 9), (b + 1, 0), (b + 2, Ly["cout"] | Ly["g"] << 16),
                (b + 3, Ly["w"]), (b + 4, Ly["g"]), (b + 5, Ly["bias"]), (b + 6, (Ly["M"] & 0xFFFF) | Ly["sh"] << 16),
                (b + 7, f7)]
    # constant job table of conv layers 0..L-2: (entry, f7); last conv: inbuf words only (outbuf at run time)
    jobs, last_in = [], []
    for l in range(len(convs)):
        b, nout = bufs[l], bufs[l]["new"] // bufs[l]["s"]
        for j in range(nout):
            inw = b["base"] + j * b["s"] * b["fb"] // 4
            if l + 1 < len(convs):
                nb = bufs[l + 1]
                outw = nb["base"] + (nb["keep"] + j) * nb["fb"] // 4
                jobs.append((l, outw | inw << 16))
            else:
                last_in.append(inw)
        if l + 1 < len(convs) and nout != bufs[l + 1]["new"]:
            raise CompileError("internal: frame counts do not chain")
    if len(last_in) != adv:
        raise CompileError("internal: last layer frames per hop != adv")
    used = lambda reg: sum(bl["bytes"] for bl in L.blobs if bl["region"] == reg)
    budget = dict(dmem_total=4 * DMEM_WORDS, firmware_reserved=fw_bytes, model_dmem_used=used("DMEM"),
                  scratch_total=4 * SCR_WORDS, model_scratch_used=used("SCRATCH"),
                  model_total=used("DMEM") + used("SCRATCH"), model_capacity=4 * dmem_limit + 4 * SCR_WORDS,
                  weights_bytes=sum(bl["bytes"] for bl in L.blobs if "weight" in bl["name"]),
                  bias_bytes=sum(bl["bytes"] for bl in L.blobs if "bias" in bl["name"]),
                  state_bytes=sum(bl["bytes"] for bl in L.blobs if bl["name"].startswith(("buf", "headbuf"))))
    checks.append(f"B7: conv buffers {[b['frames'] for b in bufs]} frames (= hardware ring capacities), head buffer "
                  f"T+E = {T}+{E} frames, {len(jobs) + adv} conv jobs/hop, budget {budget['model_total']} / "
                  f"{budget['model_capacity']} B")
    info = dict(hop=hop, S=S, T=T, C=C, H=H, K=K, gap=gap, adv=adv, E=E, head_frames=head_frames, bufs=bufs,
                headbuf=hh, hbuf=hbuf, lbuf=lbuf, e_fc1=e_fc1, e_fc2=e_fc2, n_conv=len(convs), jobs=jobs,
                last_in=last_in, cfg=cfg, budget=budget, checks=checks, blobs=L.blobs, w1c=w1c and A(w1c),
                b1c=b1c and A(b1c), M1=f1["M"], S1=f1["shift"])
    return info, L.mem


def header(info, name):
    a = lambda w: f"0x{0x10000000 + 4 * w if w < 4096 else 0x10010000 + 4 * (w - 4096):08x}u"
    b = info["bufs"]
    L = [f"/* generated by tools/fv2c_b7.py for {name}: do not edit (G10 B7, ADR-0025) */", "#pragma once",
         f"#define FV2_HOP {info['hop']}", f"#define FV2_S {info['S']}", f"#define FV2_T {info['T']}",
         f"#define FV2_C {info['C']}", f"#define FV2_H {info['H']}", f"#define FV2_K {info['K']}",
         f"#define FV2_GAP {int(info['gap'])}", f"#define FV2_NCONV {info['n_conv']}", f"#define FV2_ADV {info['adv']}",
         f"#define FV2_HBUF {a(info['hbuf'])}", f"#define FV2_LBUF {a(info['lbuf'])}",
         f"#define FV2_E_FC1 {info['e_fc1'] if info['e_fc1'] is not None else -1}", f"#define FV2_E_FC2 {info['e_fc2']}",
         f"#define B7_HEAD_BASE {a(info['headbuf'])}", f"#define B7_HEAD_WORD {info['headbuf']}u",
         f"#define B7_HBUF_WORD {info['hbuf']}u",
         f"#define B7_HEAD_FRAMES {info['head_frames']}", f"#define B7_BUF0 {a(b[0]['base'])}",
         f"#define B7_KEEP0_WORDS {b[0]['keep'] * b[0]['fb'] // 4}",
         f"#define B7_NBUF {len(b)}",
         "static const unsigned b7_buf_base[B7_NBUF] = {" + ", ".join(a(x["base"]) for x in b) + "};",
         "static const unsigned short b7_keep_words[B7_NBUF] = {" + ", ".join(str(x["keep"] * x["fb"] // 4) for x in b) + "};",
         "static const unsigned short b7_new_words[B7_NBUF] = {" + ", ".join(str(x["new"] * x["fb"] // 4) for x in b) + "};",
         f"#define B7_NJOBS {len(info['jobs'])}",
         "static const unsigned char b7_job_entry[B7_NJOBS + 1] = {" + ", ".join(str(j[0]) for j in info["jobs"]) + (", " if info["jobs"] else "") + "0};",
         "static const unsigned b7_job_f7[B7_NJOBS + 1] = {" + ", ".join(f"{j[1]}u" for j in info["jobs"]) + (", " if info["jobs"] else "") + "0u};",
         "static const unsigned b7_last_in[FV2_ADV] = {" + ", ".join(f"{w}u" for w in info["last_in"]) + "};",
         f"#define FV2_NCFG {len(info['cfg'])}",
         "static const unsigned short fv2_cfg_addr[FV2_NCFG] = {" + ", ".join(str(c[0]) for c in info["cfg"]) + "};",
         "static const unsigned fv2_cfg_data[FV2_NCFG] = {" + ", ".join(f"{c[1] & 0xFFFFFFFF}u" for c in info["cfg"]) + "};"]
    if info["gap"]:
        L += [f"#define FV2_W1 {a(info['w1c'])}", f"#define FV2_B1 {a(info['b1c'])}", f"#define FV2_M1 {info['M1']}",
              f"#define FV2_S1 {info['S1']}"]
    return "\n".join(L) + "\n"


def main():
    mpath, out = sys.argv[1], sys.argv[2]
    opt = {x.split("=")[0][2:]: x.split("=", 1)[1] for x in sys.argv[3:] if x.startswith("--") and "=" in x}
    if int(opt.get("P", 1)) != 1:
        raise SystemExit("B7: P must be 1 (as the SoC)")
    os.makedirs(out, exist_ok=True)
    mbytes = open(mpath, "rb").read()
    name = os.path.basename(mpath)
    try:
        info, mem = compile_b7(json.loads(mbytes), int(opt["hop"]), int(opt.get("fw-bytes", 2048)))
    except CompileError as e:
        json.dump(dict(model=mpath, status="REJECTED", reason=str(e)), open(os.path.join(out, "manifest.json"), "w"), indent=1)
        print(f"REJECTED: {e}")
        sys.exit(2)
    open(os.path.join(out, "fv2_model.h"), "w").write(header(info, name))
    open(os.path.join(out, "dmem.hex"), "w").write("\n".join(f"{mem.get(i, 0):08x}" for i in range(DMEM_WORDS)) + "\n")
    open(os.path.join(out, "scratch.hex"), "w").write("\n".join(f"{mem.get(4096 + i, 0):08x}" for i in range(SCR_WORDS)) + "\n")
    man = dict(abi="fv2-b7", tool="fv2c_b7 1", model=mpath, model_sha256=hashlib.sha256(mbytes).hexdigest(), status="OK",
               **{k: v for k, v in info.items() if k not in ("cfg",)}, cfg_words=len(info["cfg"]))
    json.dump(man, open(os.path.join(out, "manifest.json"), "w"), indent=1, default=str)
    print("OK", json.dumps(info["budget"]))
    for c in info["checks"]:
        print("  " + c)


if __name__ == "__main__":
    main()
