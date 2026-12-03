"""Generate model_fw.h (+ x_stream.c) for fv2_fw.c from a model JSON and a quantized input stream (.npy int8)."""
import json
import sys

import numpy as np


def flat(x):
    out = []
    for v in x:
        out.extend(flat(v) if isinstance(v, list) else [v])
    return out


def carr(name, ctype, vals):
    return f"static const {ctype} {name}[{len(vals)}] = {{{', '.join(str(int(v)) for v in vals)}}};\n"


def main(model_path, stream_npy, n_windows, hop, out_h, out_c):
    m = json.load(open(model_path))
    c = m["convs"]
    assert len(c) == 3
    S = c[0]["s"] * c[1]["s"] * c[2]["s"]
    W = m["arch"]["window"]
    T = W // S
    rf, mult = 1, 1
    for cv in c:
        rf += (cv["k"] - 1) * mult
        mult *= cv["s"]
    hist = -(-2 * rf // S) * S
    caps = [2 * (c[1]["k"] + c[1]["s"] * (S // (c[0]["s"] * c[1]["s"]))),
            2 * (c[2]["k"] + c[2]["s"] * 1), T]
    x = np.load(stream_npy).astype(np.int64)
    first_end = W - 1 + hist  # first window is warm and the dense mode has full history
    need = first_end + (n_windows - 1) * hop + 1
    assert len(x) >= need, (len(x), need)
    gap = 1 if m["fc1"].get("input") == "frame_sum" else 0
    h = [f"/* generated from {model_path.split('/')[-1]} */\n#pragma once\n#include <stdint.h>\n"]
    for k, v in dict(C0=c[0]["cout"], C1=c[1]["cout"], C2=c[2]["cout"], K0=c[0]["k"], K1=c[1]["k"], K2=c[2]["k"],
                     S0=c[0]["s"], S1=c[1]["s"], S2=c[2]["s"], M0=c[0]["M"], M1=c[1]["M"], M2=c[2]["M"],
                     SH0=c[0]["shift"], SH1=c[1]["shift"], SH2=c[2]["shift"], CAP0=caps[0], CAP1=caps[1],
                     CAP2=caps[2], T=T, WINDOW=W, HID=len(m["fc1"]["bias"]), NCLS=len(m["fc2"]["bias"]),
                     FC1M=m["fc1"]["M"], FC1SH=m["fc1"]["shift"], GAP=gap, N_WINDOWS=n_windows, HOP=hop,
                     FIRST_END=first_end, DENSE_HISTORY=hist).items():
        h.append(f"#define {k} {v}\n")
    assert c[0]["cin"] == 1
    h.append(carr("W0", "int8_t", flat(c[0]["weight"])) + carr("B0V", "int32_t", c[0]["bias"]))
    h.append(carr("W1", "int8_t", flat(c[1]["weight"])) + carr("B1V", "int32_t", c[1]["bias"]))
    h.append(carr("W2", "int8_t", flat(c[2]["weight"])) + carr("B2V", "int32_t", c[2]["bias"]))
    h.append(carr("FC1W", "int8_t", flat(m["fc1"]["weight"])) + carr("FC1B", "int32_t", m["fc1"]["bias"]))
    h.append(carr("FC2W", "int8_t", flat(m["fc2"]["weight"])) + carr("FC2B", "int32_t", m["fc2"]["bias"]))
    open(out_h, "w").write("".join(h))
    xs = x[:need]
    open(out_c, "w").write("#include <stdint.h>\nconst int32_t X_LEN = %d;\nconst int8_t X_STREAM[%d] __attribute__((aligned(4))) = {%s};\n"
                           % (len(xs), len(xs), ",".join(map(str, xs))))
    print(json.dumps(dict(T=T, rf=rf, dense_history=hist, caps=caps, first_end=first_end, windows=n_windows,
                          hop=hop, stream_len=int(need), gap=gap)))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5], sys.argv[6])


# ---------------- B1 (custom-ISA) packed weights ----------------
def pack_words(bytes_list):
    assert len(bytes_list) % 4 == 0
    out = []
    for i in range(0, len(bytes_list), 4):
        w = 0
        for k in range(4):
            w |= (int(bytes_list[i + k]) & 0xff) << (8 * k)
        out.append(w if w < 2 ** 31 else w - 2 ** 32)
    return out


def b1_arrays(m):
    """Packed int8 weights matching the B1 kernels in fv2_fw_b1.c (time ascending within a window)."""
    import numpy as np
    c = m["convs"]
    W0 = np.array(c[0]["weight"])  # [cout][1][k], tap i = input n*s+s-1-i
    K0 = c[0]["k"]
    w0p = []
    for co in range(c[0]["cout"]):
        w0p += pack_words([W0[co, 0, K0 - 1 - j] for j in range(K0)])  # byte j <-> x[n*s+s-K0+j]
    def per_step(W, cin, k):
        out = []
        for co in range(W.shape[0]):
            for t in range(k):              # t ascending time: tap i = k-1-t
                out += pack_words([W[co, ci, k - 1 - t] for ci in range(cin)])
        return out
    w1p = per_step(np.array(c[1]["weight"]), c[1]["cin"], c[1]["k"])
    w2p = per_step(np.array(c[2]["weight"]), c[2]["cin"], c[2]["k"])
    fc1 = np.array(m["fc1"]["weight"])
    fc1p = pack_words(fc1.reshape(-1).tolist()) if m["fc1"].get("input") != "frame_sum" else []
    return w0p, w1p, w2p, fc1p


def emit_b1(m, out_h):
    w0p, w1p, w2p, fc1p = b1_arrays(m)
    s = ["#pragma once\n#include <stdint.h>\n",
         carr("W0P", "int32_t", w0p), carr("W1P", "int32_t", w1p), carr("W2P", "int32_t", w2p)]
    if fc1p:
        s.append(carr("FC1P", "int32_t", fc1p))
    open(out_h, "w").write("".join(s))


if __name__ == "__main__" and len(sys.argv) > 7:
    emit_b1(json.load(open(sys.argv[1])), sys.argv[7])
