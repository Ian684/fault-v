"""Evaluate the frozen G1 speech models on the sealed test split EXACTLY ONCE.

Refuses to run if (a) any hash in models/manifests/freeze_g1.json changed, or (b) a test result already exists.
Metrics: per-clip FP32 and INT8 accuracy, macro-F1, confusion matrix, speaker-block bootstrap 95% CI.
INT8 path = runtime stream engine + integer head (oracle-exact). Writes evidence/g1/test_once/<model>.json.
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
OUT = os.path.join(V2, "evidence", "g1", "test_once")


def sha(p):
    return hashlib.sha256(open(os.path.join(V2, p), "rb").read()).hexdigest()


def macro_f1(cm):
    f = []
    for k in range(cm.shape[0]):
        tp = cm[k, k]
        p = tp / max(cm[:, k].sum(), 1)
        r = tp / max(cm[k, :].sum(), 1)
        f.append(0.0 if p + r == 0 else 2 * p * r / (p + r))
    return float(np.mean(f))


def main():
    fr = json.load(open(os.path.join(V2, "models", "manifests", "freeze_g1.json")))
    bad = [p for p, h in fr["code"].items() if sha(p) != h]
    for k, m in fr["models"].items():
        if sha(m["model"]) != m["model_sha256"] or sha(m["fp32"]) != m["fp32_sha256"]:
            bad.append(k)
    if bad:
        raise SystemExit(f"REFUSED: frozen items changed: {bad}")
    os.makedirs(OUT, exist_ok=True)
    if any(f.endswith(".json") for f in os.listdir(OUT)):
        raise SystemExit("REFUSED: test already evaluated once (evidence/g1/test_once exists)")
    os.environ["FAULTV2_UNSEAL_TEST"] = "1"
    spec = importlib.util.spec_from_file_location("sd", os.path.join(V2, "models", "speech_pilot", "data.py"))
    sd = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sd)
    import train
    from stream_sim import CertifiedHead, StreamEngine, relu_rq
    recs = sd.recordings("test")
    spk = [r["group"] for r in recs]
    y = np.array([r["label"] for r in recs])
    rng = np.random.default_rng(20261203)
    for key, info in fr["models"].items():
        m = json.load(open(os.path.join(V2, info["model"])))
        a = m["arch"]
        train.ARCH.update(window=a["window"], convs=a["convs"], head=a["head"], classes=a["classes"], hidden=a["hidden"])
        net = train.Net()
        net.load_state_dict(torch.load(os.path.join(V2, info["fp32"])))
        net.eval()
        sc = m["input_scale"]
        S = int(np.prod([c["s"] for c in a["convs"]]))
        X = np.stack([sd.quantize_signal(r["signal"], sc) for r in recs])
        with torch.no_grad():
            fp = np.concatenate([net(torch.tensor(X[i:i + 256] * sc, dtype=torch.float32)[:, None, :])[0].argmax(1).numpy()
                                 for i in range(0, len(X), 256)])
        hd = None if a["head"] == "gap" else CertifiedHead(m)
        q = []
        for x in X:
            e = StreamEngine(m, S)
            e.push(x)
            frames, _ = e.frames_for_window((len(x) // S) * S - 1)
            if hd:
                q.append(hd.full(frames)[0])
            else:
                h = relu_rq(np.array(m["fc1"]["bias"]) + np.array(m["fc1"]["weight"]) @ frames.sum(axis=1),
                            m["fc1"]["M"], m["fc1"]["shift"])
                q.append(int(np.argmax(np.array(m["fc2"]["bias"]) + np.array(m["fc2"]["weight"]) @ h)))
        q = np.array(q)
        K = a["classes"]
        cm = np.zeros((K, K), dtype=int)
        for t, p in zip(y, q):
            cm[t, p] += 1
        speakers = sorted(set(spk))
        idx_by = {s: [i for i, g in enumerate(spk) if g == s] for s in speakers}
        boots = []
        for _ in range(2000):
            pick = rng.choice(len(speakers), len(speakers), replace=True)
            ii = np.concatenate([idx_by[speakers[j]] for j in pick])
            boots.append(float(np.mean(q[ii] == y[ii])))
        res = dict(model_key=key, model=info["model"], model_sha256=info["model_sha256"], clips=int(len(y)),
                   speakers=len(speakers), fp32_acc=float(np.mean(fp == y)), int8_acc=float(np.mean(q == y)),
                   int8_minus_fp32_pp=100 * float(np.mean(q == y) - np.mean(fp == y)), int8_macro_f1=macro_f1(cm),
                   int8_acc_ci95_speaker_bootstrap=[float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
                   confusion_matrix=cm.tolist(), classes=sd.CLASSES, bootstrap_draws=2000, bootstrap_seed=20261203,
                   freeze_manifest_sha256=sha("models/manifests/freeze_g1.json"),
                   note="evaluated once after freeze; window = last stride-aligned frame of each 1.024 s clip slot")
        json.dump(res, open(os.path.join(OUT, key + ".json"), "w"), indent=1)
        print(json.dumps({k: res[k] for k in ["model_key", "clips", "speakers", "fp32_acc", "int8_acc",
                                               "int8_minus_fp32_pp", "int8_macro_f1", "int8_acc_ci95_speaker_bootstrap"]}))


if __name__ == "__main__":
    main()
