"""Paderborn (secondary domain) evaluation: FP32 and INT8 window accuracy, macro-F1, bearing-block bootstrap CI.

  python pu_eval.py tune  model.json [...]        # model selection (tune only)
  python pu_eval.py test                          # frozen models in models/manifests/freeze_g1_pu.json, ONCE
Windows: every 512 samples (32 ms at 16 kHz) on each 4 s recording, window = 1024 samples, warm (>= RF history).
INT8 path = runtime stream engine (hop 512) + integer head; FP32 = torch on the same quantized windows.
"""
import hashlib
import importlib.util
import json
import os
import sys

import numpy as np
import torch

V2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(V2, "runtime"), os.path.join(V2, "models", "cwru_pilot")]
HOP = 512
OUT = os.path.join(V2, "evidence", "g1", "test_once_pu")


def sha(p):
    return hashlib.sha256(open(os.path.join(V2, p), "rb").read()).hexdigest()


def load_pu():
    spec = importlib.util.spec_from_file_location("pu", os.path.join(V2, "models", "paderborn", "data.py"))
    pu = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pu)
    return pu


def evaluate(model_path, recs, pu, rng=None):
    import train
    from stream_sim import CertifiedHead, StreamEngine, relu_rq
    m = json.load(open(model_path))
    a = m["arch"]
    train.ARCH.update(window=a["window"], convs=a["convs"], head=a["head"], classes=a["classes"], hidden=a["hidden"])
    net = train.Net()
    net.load_state_dict(torch.load(os.path.splitext(model_path)[0] + "_fp32.pt"))
    net.eval()
    W, sc = a["window"], m["input_scale"]
    hd = None if a["head"] == "gap" else CertifiedHead(m)
    y, q, f, grp = [], [], [], []
    for r in recs:
        x = pu.quantize_signal(r["signal"], sc)
        e = StreamEngine(m, HOP)
        e.push(x)
        ends = list(range(W - 1 + HOP, len(x), HOP))   # skip the first (cold) window
        segs = []
        for t in ends:
            frames, _ = e.frames_for_window(t)
            if hd:
                q.append(hd.full(frames)[0])
            else:
                h = relu_rq(np.array(m["fc1"]["bias"]) + np.array(m["fc1"]["weight"]) @ frames.sum(axis=1),
                            m["fc1"]["M"], m["fc1"]["shift"])
                q.append(int(np.argmax(np.array(m["fc2"]["bias"]) + np.array(m["fc2"]["weight"]) @ h)))
            segs.append(x[t + 1 - W - 128: t + 1])
            y.append(r["label"])
            grp.append(r["group"])
        with torch.no_grad():
            f.extend(net(torch.tensor(np.stack(segs) * sc, dtype=torch.float32)[:, None, :])[0].argmax(1).tolist())
    y, q, f = map(np.array, (y, q, f))
    K = a["classes"]
    cm = np.zeros((K, K), dtype=int)
    for t, p in zip(y, q):
        cm[t, p] += 1
    f1 = []
    for k in range(K):
        tp = cm[k, k]
        pr, rc = tp / max(cm[:, k].sum(), 1), tp / max(cm[k, :].sum(), 1)
        f1.append(0.0 if pr + rc == 0 else 2 * pr * rc / (pr + rc))
    res = dict(model=os.path.relpath(model_path, V2).replace("\\", "/"), windows=int(len(y)),
               groups=sorted(set(grp)), fp32_acc=float(np.mean(f == y)), int8_acc=float(np.mean(q == y)),
               int8_minus_fp32_pp=100 * float(np.mean(q == y) - np.mean(f == y)), int8_macro_f1=float(np.mean(f1)),
               confusion_matrix=cm.tolist(), per_group_int8_acc={g: float(np.mean((q == y)[np.array(grp) == g]))
                                                                 for g in sorted(set(grp))})
    if rng is not None:
        gs = sorted(set(grp))
        idx = {g: np.where(np.array(grp) == g)[0] for g in gs}
        boots = [float(np.mean((q == y)[np.concatenate([idx[gs[j]] for j in rng.choice(len(gs), len(gs))])]))
                 for _ in range(2000)]
        res["int8_acc_ci95_bearing_bootstrap"] = [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]
        res["bootstrap"] = dict(draws=2000, seed=20261203, unit="bearing")
    return res


def main():
    mode = sys.argv[1]
    pu = load_pu()
    if mode == "tune":
        recs = pu.recordings("tune")
        for p in sys.argv[2:]:
            r = evaluate(p, recs, pu)
            print(json.dumps({k: r[k] for k in ["model", "windows", "fp32_acc", "int8_acc", "int8_minus_fp32_pp",
                                                 "int8_macro_f1", "per_group_int8_acc"]}), flush=True)
        return
    fr = json.load(open(os.path.join(V2, "models", "manifests", "freeze_g1_pu.json")))
    bad = [p for p, h in fr["code"].items() if sha(p) != h]
    bad += [k for k, m in fr["models"].items() if sha(m["model"]) != m["model_sha256"] or sha(m["fp32"]) != m["fp32_sha256"]]
    if bad:
        raise SystemExit(f"REFUSED: frozen items changed: {bad}")
    os.makedirs(OUT, exist_ok=True)
    if any(n.endswith(".json") for n in os.listdir(OUT)):
        raise SystemExit("REFUSED: Paderborn test already evaluated once")
    os.environ["FAULTV2_UNSEAL_TEST"] = "1"
    recs = pu.recordings("test")
    for key, m in fr["models"].items():
        r = evaluate(os.path.join(V2, m["model"]), recs, pu, np.random.default_rng(20261203))
        r["freeze_manifest_sha256"] = sha("models/manifests/freeze_g1_pu.json")
        json.dump(r, open(os.path.join(OUT, key + ".json"), "w"), indent=1)
        print(json.dumps({k: r[k] for k in ["model", "windows", "fp32_acc", "int8_acc", "int8_minus_fp32_pp",
                                             "int8_macro_f1", "int8_acc_ci95_bearing_bootstrap"]}), flush=True)


if __name__ == "__main__":
    main()
