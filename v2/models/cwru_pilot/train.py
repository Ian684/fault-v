"""Train the G0 pilot causal Conv1D model on CWRU train split and export an INT8 model.

Integer semantics are defined in v2/spec/numeric_contract.md (RQNT8-compatible requant).
Usage: python train.py --out model_int8.json [--seed 1]
"""
import argparse
import hashlib
import json
import math
import os
import sys

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

sys.path.insert(0, os.path.dirname(__file__))
import data  # noqa: E402

ARCH = dict(
    window=1024,
    convs=[dict(cin=1, cout=8, k=8, s=4), dict(cin=8, cout=16, k=4, s=4), dict(cin=16, cout=16, k=4, s=2)],
    hidden=16,
    classes=4,
    head="flat",  # 'flat': FC1 over frame-major T*C features; 'gap': FC1 over the per-channel sum of the T frames
    classset="cwru4",
)
HIST = 128  # history samples fed in training (receptive field is 68)


class Net(nn.Module):
    def __init__(self):
        super().__init__()
        self.convs = nn.ModuleList([nn.Conv1d(c["cin"], c["cout"], c["k"], stride=c["s"]) for c in ARCH["convs"]])
        t = ARCH["window"]
        for c in ARCH["convs"]:
            t //= c["s"]
        self.frames = t
        fan_in = t * ARCH["convs"][-1]["cout"] if ARCH["head"] == "flat" else ARCH["convs"][-1]["cout"]
        self.fc1 = nn.Linear(fan_in, ARCH["hidden"])
        self.fc2 = nn.Linear(ARCH["hidden"], ARCH["classes"])

    def features(self, x):  # x: (B,1,HIST+W) ; causal pad k-s on the left
        acts = []
        for conv, c in zip(self.convs, ARCH["convs"]):
            x = F.relu(conv(F.pad(x, (c["k"] - c["s"], 0))))
            acts.append(x)
        return acts

    def forward(self, x):
        acts = self.features(x)
        f = acts[-1][:, :, -self.frames:]  # last T frames belong to the window
        if ARCH["head"] == "gap":
            f = f.mean(dim=2)  # integer form: per-channel rolling sum of T frames, 1/T folded into the requant
        else:
            f = f.permute(0, 2, 1).reshape(f.shape[0], -1)  # frame-major (f*C + c)
        h = F.relu(self.fc1(f))
        return self.fc2(h), acts + [h]


def make_windows(recs, scale, stride, cap):
    xs, ys = [], []
    L = HIST + ARCH["window"]
    for r in recs:
        q = data.quantize_signal(r["signal"], scale).astype(np.float32) * scale
        starts = list(range(0, len(q) - L + 1, stride))[:cap]
        for s0 in starts:
            xs.append(q[s0:s0 + L])
            ys.append(r["label"])
    return torch.tensor(np.stack(xs))[:, None, :], torch.tensor(ys)


def rqnt_params(real):
    """Pick (M, sh) with M in [2^14, 2^15) and real ~= M / 2^sh."""
    sh = 0
    while real * (1 << sh) < (1 << 14):
        sh += 1
    M = int(round(real * (1 << sh)))
    if M >= (1 << 15):
        M //= 2
        sh -= 1
    if not (0 < sh <= 31):
        raise ValueError(f"shift {sh} outside RQNT8 5-bit field")
    return M, sh


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--epochs", type=int, default=12)
    ap.add_argument("--dataset", default="cwru", choices=["cwru", "speech"])
    ap.add_argument("--classset", default="cwru4")
    ap.add_argument("--cap-per-class", type=int, default=2000)
    ap.add_argument("--head", default="flat", choices=["flat", "gap"])
    a = ap.parse_args()
    global data
    if a.dataset == "speech":
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "speech_data", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "speech_pilot", "data.py"))
        data = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(data)
        ARCH["window"] = data.CLIP
        ARCH["convs"] = [dict(cin=1, cout=8, k=16, s=8), dict(cin=8, cout=16, k=8, s=4), dict(cin=16, cout=8, k=8, s=4)]
    ARCH["dataset"] = a.dataset
    ARCH["head"] = a.head
    ARCH["classset"] = a.classset
    ARCH["classes"] = len(data.CLASSSETS[a.classset][0])
    torch.manual_seed(a.seed)
    np.random.seed(a.seed)
    if a.dataset == "speech":
        train = data.recordings("train", a.classset, cap_per_class=a.cap_per_class)
        tune = data.recordings("tune", a.classset)
    else:
        train = data.recordings("train", a.classset)
        tune = data.recordings("tune", a.classset)
    scale = data.input_scale(train)
    Xtr, Ytr = make_windows(train, scale, 128, 900)
    Xtu, Ytu = make_windows(tune, scale, 512, 10**9)
    net = Net()
    opt = torch.optim.Adam(net.parameters(), lr=2e-3)
    for ep in range(a.epochs):
        perm = torch.randperm(len(Xtr))
        net.train()
        for i in range(0, len(perm), 128):
            idx = perm[i:i + 128]
            loss = F.cross_entropy(net(Xtr[idx])[0], Ytr[idx])
            opt.zero_grad()
            loss.backward()
            opt.step()
        net.eval()
        with torch.no_grad():
            acc = (net(Xtu)[0].argmax(1) == Ytu).float().mean().item()
        print(f"epoch {ep} loss {loss.item():.4f} tune_fp32_acc {acc:.4f}", flush=True)

    # ---- post-training quantization (calibration = train windows only) ----
    net.eval()
    with torch.no_grad():
        _, acts = net(Xtr)
    act_scale = [float(np.percentile(t.numpy(), 99.99) / 127.0) or 1e-6 for t in acts]
    layers = []
    s_in = scale
    mods = list(net.convs) + [net.fc1]
    for li, m in enumerate(mods):
        w = m.weight.detach().numpy().astype(np.float64)
        b = m.bias.detach().numpy().astype(np.float64)
        if li == len(ARCH["convs"]) and ARCH["head"] == "gap":
            s_in = s_in / net.frames  # FC1 input is the integer sum of T frames
        sw = np.abs(w).max() / 127.0
        wq = np.clip(np.round(w / sw), -127, 127).astype(int)
        bq = np.round(b / (sw * s_in)).astype(int)
        s_out = act_scale[li]
        M, sh = rqnt_params(sw * s_in / s_out)
        L = dict(weight=wq.tolist(), bias=bq.tolist(), M=M, shift=sh)
        if li < len(ARCH["convs"]):
            L.update(ARCH["convs"][li])
        else:  # fc1 weight layout (hidden, frames*channels) frame-major
            L.update(dict(kind="fc", fan_in=int(wq.shape[1]), input="frame_sum" if ARCH["head"] == "gap" else "frames"))
        layers.append(L)
        s_in = s_out
    w2 = net.fc2.weight.detach().numpy().astype(np.float64)
    b2 = net.fc2.bias.detach().numpy().astype(np.float64)
    s2 = np.abs(w2).max() / 127.0
    head = dict(weight=np.clip(np.round(w2 / s2), -127, 127).astype(int).tolist(),
                bias=np.round(b2 / (s2 * s_in)).astype(int).tolist())
    model = dict(format="faultv2-int8-causal-conv1d-v0", arch=ARCH, input_scale=scale,
                 convs=layers[:3], fc1=layers[3], fc2=head, classes=data.CLASSSETS[a.classset][0],
                 training=dict(seed=a.seed, epochs=a.epochs, train_groups=[r["group"] for r in train],
                               tune_fp32_acc=acc, calibration="train windows, 99.99th pct activations"))
    blob = json.dumps(model, sort_keys=True).encode()
    model["model_sha256_of_body"] = hashlib.sha256(blob).hexdigest()
    with open(a.out, "w") as f:
        json.dump(model, f)
    print("wrote", a.out, model["model_sha256_of_body"])
    torch.save(net.state_dict(), os.path.splitext(a.out)[0] + "_fp32.pt")


if __name__ == "__main__":
    main()
