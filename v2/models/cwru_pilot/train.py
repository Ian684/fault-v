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


def fq_w(w):
    """Per-tensor symmetric INT8 weight fake-quant with straight-through gradient (matches the exporter)."""
    sc = w.detach().abs().max() / 127.0
    q = torch.clamp(torch.round(w / sc), -127, 127) * sc
    return w + (q - w).detach()


def fq_a(a, sc):
    """Post-ReLU activation fake-quant to [0,127]*sc (export uses the same sc)."""
    q = torch.clamp(torch.round(a / sc), 0, 127) * sc
    return a + (q - a).detach()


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
        self.qat = None  # list of activation scales [conv1, conv2, conv3, fc1] when QAT is active

    def features(self, x):  # x: (B,1,HIST+W) ; causal pad k-s on the left
        acts = []
        for li, (conv, c) in enumerate(zip(self.convs, ARCH["convs"])):
            w = fq_w(conv.weight) if self.qat else conv.weight
            x = F.relu(F.conv1d(F.pad(x, (c["k"] - c["s"], 0)), w, conv.bias, stride=c["s"]))
            if self.qat:
                x = fq_a(x, self.qat[li])
            acts.append(x)
        return acts

    def forward(self, x):
        acts = self.features(x)
        f = acts[-1][:, :, -self.frames:]  # last T frames belong to the window
        if ARCH["head"] == "gap":
            f = f.mean(dim=2)  # integer form: per-channel rolling sum of T frames, 1/T folded into the requant
        else:
            f = f.permute(0, 2, 1).reshape(f.shape[0], -1)  # frame-major (f*C + c)
        if self.qat:
            h = fq_a(F.relu(F.linear(f, fq_w(self.fc1.weight), self.fc1.bias)), self.qat[3])
            return F.linear(h, fq_w(self.fc2.weight), self.fc2.bias), acts + [h]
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
    ap.add_argument("--dataset", default="cwru", choices=["cwru", "speech", "paderborn"])
    ap.add_argument("--classset", default="cwru4")
    ap.add_argument("--cap-per-class", type=int, default=2000)
    ap.add_argument("--qat-epochs", type=int, default=0)
    ap.add_argument("--init-from", default=None, help="load a saved *_fp32.pt state dict before training/export")
    ap.add_argument("--input-pct", type=float, default=99.9, help="train-split percentile of |x| mapped to 127")
    ap.add_argument("--head", default="flat", choices=["flat", "gap"])
    ap.add_argument("--arch", default=None, choices=[None, "speech_a", "speech_c", "speech_d"],
                    help="speech conv presets (ADR-0010); default keeps the dataset's original architecture")
    ap.add_argument("--hidden", type=int, default=None)
    ap.add_argument("--aug-shift", type=int, default=0, help="train-only random time shift (samples), zero fill")
    ap.add_argument("--lr", type=float, default=2e-3)
    ap.add_argument("--train-stride", type=int, default=128)
    ap.add_argument("--aug-gain", type=float, default=0.0, help="train-only random gain in [1/g, g] (0 = off)")
    ap.add_argument("--early-stop", action="store_true", help="keep the epoch with the best tune accuracy")
    ap.add_argument("--train-cap", type=int, default=900)
    a = ap.parse_args()
    global data
    if a.dataset == "speech":
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "speech_data", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "speech_pilot", "data.py"))
        data = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(data)
        ARCH["window"] = data.CLIP
        presets = {
            "speech_a": [dict(cin=1, cout=8, k=16, s=8), dict(cin=8, cout=16, k=8, s=4), dict(cin=16, cout=8, k=8, s=4)],
            "speech_c": [dict(cin=1, cout=16, k=32, s=8), dict(cin=16, cout=24, k=8, s=4), dict(cin=24, cout=16, k=8, s=8)],
            "speech_d": [dict(cin=1, cout=16, k=32, s=8), dict(cin=16, cout=32, k=8, s=4), dict(cin=32, cout=16, k=8, s=8)],
        }
        ARCH["convs"] = presets[a.arch or "speech_a"]
        ARCH["arch_preset"] = a.arch or "speech_a"
    if a.dataset == "paderborn":  # ADR-0012: formal secondary domain; CWRU-style conv stack at 16 kHz
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "pu_data", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "paderborn", "data.py"))
        data = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(data)
    if a.hidden:
        ARCH["hidden"] = a.hidden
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
    off = data.HIST if a.dataset == "speech" else 0
    scale = float(np.percentile(np.concatenate([np.abs(r["signal"][off:]) for r in train]), a.input_pct) / 127.0)
    Xtr, Ytr = make_windows(train, scale, a.train_stride, a.train_cap)
    Xtu, Ytu = make_windows(tune, scale, 512, 10**9)
    net = Net()
    if a.init_from:
        net.load_state_dict(torch.load(a.init_from))
    acc = float("nan")
    opt = torch.optim.Adam(net.parameters(), lr=a.lr)
    n_bytes = sum(p_.numel() for n_, p_ in net.named_parameters() if n_.endswith("weight"))
    print(f"model int8 weight bytes {n_bytes} (+ int32 biases)", flush=True)

    def augment(xb):
        if a.aug_gain:
            lg = np.log(a.aug_gain)
            xb = xb * torch.exp(torch.empty(xb.shape[0], 1, 1).uniform_(-lg, lg))
        if not a.aug_shift:
            return xb
        out = torch.zeros_like(xb)
        for b_, sh_ in enumerate(torch.randint(-a.aug_shift, a.aug_shift + 1, (xb.shape[0],)).tolist()):
            if sh_ >= 0:
                out[b_, :, sh_:] = xb[b_, :, :xb.shape[2] - sh_]
            else:
                out[b_, :, :sh_] = xb[b_, :, -sh_:]
        return out
    for ep in range(a.epochs):
        perm = torch.randperm(len(Xtr))
        net.train()
        for i in range(0, len(perm), 128):
            idx = perm[i:i + 128]
            loss = F.cross_entropy(net(augment(Xtr[idx]))[0], Ytr[idx])
            opt.zero_grad()
            loss.backward()
            opt.step()
        net.eval()
        with torch.no_grad():
            acc = (net(Xtu)[0].argmax(1) == Ytu).float().mean().item()
        print(f"epoch {ep} loss {loss.item():.4f} tune_fp32_acc {acc:.4f}", flush=True)
        if a.early_stop and (ep == 0 or acc > best_acc):
            best_acc, best_ep = acc, ep
            best_state = {k_: v_.clone() for k_, v_ in net.state_dict().items()}
    if a.early_stop and a.epochs:
        net.load_state_dict(best_state)
        acc = best_acc
        print(f"early-stop: restored epoch {best_ep} tune_fp32_acc {best_acc:.4f}", flush=True)

    # ---- calibration (train windows only) ----
    net.eval()
    with torch.no_grad():
        _, acts = net(Xtr)
    act_scale = [float(np.percentile(t.numpy(), 99.99) / 127.0) or 1e-6 for t in acts]
    if a.init_from and a.epochs == 0:
        with torch.no_grad():
            acc = (net(Xtu)[0].argmax(1) == Ytu).float().mean().item()
    acc_fp32 = acc
    if a.qat_epochs:
        net.qat = act_scale  # fixed activation scales; weights re-quantized every step
        opt = torch.optim.Adam(net.parameters(), lr=5e-4)
        for ep in range(a.qat_epochs):
            perm = torch.randperm(len(Xtr))
            net.train()
            for i in range(0, len(perm), 128):
                idx = perm[i:i + 128]
                loss = F.cross_entropy(net(augment(Xtr[idx]))[0], Ytr[idx])
                opt.zero_grad()
                loss.backward()
                opt.step()
            net.eval()
            with torch.no_grad():
                acc = (net(Xtu)[0].argmax(1) == Ytu).float().mean().item()
            print(f"qat epoch {ep} loss {loss.item():.4f} tune_fakequant_acc {acc:.4f}", flush=True)
        net.qat = None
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
        if li < len(ARCH["convs"]):
            # numeric contract: tap i multiplies input index n*s+s-1-i (newest first); torch conv1d is
            # cross-correlation (tap i multiplies the i-th oldest input of the window) -> reverse the taps.
            wq = wq[:, :, ::-1]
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
                 training=dict(seed=a.seed, epochs=a.epochs, aug_gain=a.aug_gain, early_stop=a.early_stop, qat_epochs=a.qat_epochs, input_pct=a.input_pct,
                               init_from=os.path.basename(a.init_from) if a.init_from else None,
                               exporter="v1-taps-reversed (ADR-0009)",
                               train_groups=sorted({r["group"] for r in train}),
                               tune_fp32_acc=acc_fp32, tune_fakequant_acc=(acc if a.qat_epochs else None), calibration="train windows, 99.99th pct activations (fixed during QAT)"))
    blob = json.dumps(model, sort_keys=True).encode()
    model["model_sha256_of_body"] = hashlib.sha256(blob).hexdigest()
    with open(a.out, "w") as f:
        json.dump(model, f)
    print("wrote", a.out, model["model_sha256_of_body"])
    torch.save(net.state_dict(), os.path.splitext(a.out)[0] + "_fp32.pt")


if __name__ == "__main__":
    main()
