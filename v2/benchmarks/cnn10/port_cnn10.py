"""The 1.0 CNN (demo/fault-v-cnn-demo-v1.0) as a model the 2.0 compiler accepts unchanged (spec section 11, row "original CNN").

  python -I port_cnn10.py <out dir> [n held-out windows, default 1000]

The 1.0 network: 20 int8 samples, 3 filters of 6 taps with stride 2 (8 positions), RQNT8 + ReLU, dense 24 -> 4, RQNT8, argmax.
The 2.0 compiler wants a first stride that is a multiple of 4, filter counts and window sizes that are multiples of 4, and a
two-layer head. The same integers in that shape:
  - conv k=8, s=4, 8 filters: filters 0-2 are the 1.0 filters at the even position of the window, 3-5 the same filters two
    samples later (the odd position), 6-7 zero.
  - 20 samples give 5 frames. Frame 0 looks at samples before the window, so its dense weights are 0.
  - RQNT8 rounds half away from zero, so rq(-v) = -rq(v): each logit is relu(rq(v)) - relu(rq(-v)), two hidden units and a
    +1/-1 output layer. Only v <= -8160 differs (-127 instead of the 1.0 clamp -128); the count is checked and written down.
Writes model.json, stream.npy (the 4 demo cases, then held-out windows from the 1.0 generator, seed 2026) and check.json.
"""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[3]
DEMO = REPO / "demo/fault-v-cnn-demo-v1.0"
sys.dont_write_bytecode = True


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def rq(v, sh):
    return np.clip(np.sign(v) * ((np.abs(v) + (1 << (sh - 1))) >> sh), -128, 127)


def main():
    out, n = Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 1000
    out.mkdir(parents=True, exist_ok=True)
    m1 = json.loads((DEMO / "model.json").read_text(encoding="utf-8"))
    man = json.loads((DEMO / "cnn_build/cnn_manifest.json").read_text(encoding="utf-8"))
    F, W, b = np.array(m1["conv_weights"]), np.array(m1["fc_weights"]), np.array(m1["fc_bias"])
    assert F.shape == (3, 6) and W.shape == (4, 24) and m1["conv_bias"] == [0, 0, 0]
    assert m1["conv_scale"] == [1, 4] and m1["fc_scale"] == [1, 6]

    taps = np.zeros((8, 8), dtype=int)                         # [filter][sample of the 8-sample window], oldest first
    taps[0:3, 0:6] = F
    taps[3:6, 2:8] = F
    fc = np.zeros((4, 5, 8), dtype=int)                        # [class][frame][channel]
    for p in range(8):
        fc[:, 1 + p // 2, 3 * (p % 2):3 * (p % 2) + 3] = W[:, 3 * p:3 * p + 3]
    fc = fc.reshape(4, 40)
    w1 = np.stack([s * fc[k] for k in range(4) for s in (1, -1)])
    b1 = [int(s * b[k]) for k in range(4) for s in (1, -1)]
    w2 = np.zeros((4, 8), dtype=int)
    for k in range(4):
        w2[k, 2 * k], w2[k, 2 * k + 1] = 1, -1
    model = dict(
        name="cnn10_port", source="demo/fault-v-cnn-demo-v1.0/model.json", arch=dict(window=20),
        convs=[dict(weight=taps[:, None, ::-1].tolist(), bias=[0] * 8, k=8, s=4, cout=8, M=1, shift=4)],
        fc1=dict(weight=w1.tolist(), bias=b1, M=1, shift=6), fc2=dict(weight=w2.tolist(), bias=[0] * 4))
    (out / "model.json").write_text(json.dumps(model), encoding="utf-8", newline="\n")

    # the 1.0 arithmetic, against the four demo cases recorded in 1.0
    def v1(x):
        raw = np.array([[int(f @ x[2 * p:2 * p + 6]) for f in F] for p in range(8)]).reshape(-1)
        feat = np.maximum(rq(raw, 4), 0)
        d = W @ feat + b
        return raw, feat, d, rq(d, 6)

    for c in man["cases"][:4]:
        raw, feat, d, z = v1(np.array(c["input"]))
        e = c["expected"]
        assert [raw.tolist(), feat.tolist(), d.tolist(), z.tolist(), int(z.argmax())] == [
            e["conv_raw"], e["features"], e["dense_raw"], e["logits"], e["prediction"]], c["id"]
    tx, ty, _ = load("train_model", DEMO / "train_model.py").data(2026, 250)
    pick = np.random.default_rng(0).permutation(len(tx))[:n]
    x = np.concatenate([np.array([c["input"] for c in man["cases"][:4]]), tx[pick]])
    y = np.concatenate([[c["expected"]["prediction"] for c in man["cases"][:4]], ty[pick]])
    ref = np.array([v1(v)[3] for v in x])
    np.save(out / "stream.npy", x.reshape(-1).astype(np.int64))
    np.save(out / "logits_v1.npy", ref)

    # the ported model in the 2.0 arithmetic (layer code of the independent reference; its window() is written for three
    # conv layers, this model has one): same logits and class as the 1.0 arithmetic
    sys.path.insert(0, str(REPO / "v2/reference"))
    from oracle import Oracle, relu_rqnt8
    o, s = Oracle(model), x.reshape(-1)
    assert o.T == 5
    pad = np.concatenate([np.zeros(8, dtype=np.int64), s])
    z2 = []
    for i in range(len(x)):
        fr = o._layer(0, 5 * i, 5 * i + 4, lambda lo, hi: pad[None, lo + 8:hi + 9])
        h = [relu_rqnt8(o.B1[j] + int(o.W1[j] @ fr.T.reshape(-1)), 1, 6) for j in range(8)]
        z2.append([o.B2[k] + int(o.W2[k] @ np.array(h)) for k in range(4)])
    z2 = np.array(z2)
    cls = z2.argmax(1)
    clamp = int((ref == -128).sum())
    diff = int((z2 != np.maximum(ref, -127)).sum())
    res = dict(windows=len(x), logits_different=diff, logits_at_minus_128=clamp, class_different=int((cls != ref.argmax(1)).sum()),
               correct_of_heldout=int((cls[4:] == y[4:]).sum()), heldout=len(x) - 4,
               macs_per_window_v1=3 * 6 * 8 + 24 * 4, macs_per_window_port=5 * 8 * 8 + 8 * 40 + 4 * 8,
               sha256={p: hashlib.sha256((q).read_bytes()).hexdigest() for p, q in (
                   ("demo model.json", DEMO / "model.json"), ("demo cnn_manifest.json", DEMO / "cnn_build/cnn_manifest.json"),
                   ("model.json", out / "model.json"), ("stream.npy", out / "stream.npy"))})
    (out / "check.json").write_text(json.dumps(res, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps(res))
    sys.exit(bool(diff or res["class_different"]))


if __name__ == "__main__":
    main()
