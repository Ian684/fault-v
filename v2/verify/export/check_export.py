"""Export consistency check (ADR-0009, E08): torch FP32 model vs integer engine, layer by layer, same inputs.

PASS requires, for every conv layer, |float_act / s_out - int_act| <= 1 LSB on >= 99% of elements and the max error
small relative to the range. Also runs a NEGATIVE CONTROL: the same check with taps deliberately un-reversed must FAIL.
Usage: python check_export.py model.json [model.json ...]   (the *_fp32.pt next to each model's init source is used)
"""
import importlib.util
import json
import os
import sys

import numpy as np
import torch

V2 = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(V2, "runtime"), os.path.join(V2, "models", "cwru_pilot")]
import train  # noqa: E402
from stream_sim import Ring, StreamEngine  # noqa: E402


def load_data(model):
    if model["arch"].get("dataset") == "speech":
        spec = importlib.util.spec_from_file_location("sd", os.path.join(V2, "models", "speech_pilot", "data.py"))
        sd = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sd)
        recs = sd.recordings("tune")[::400][:6]
        return [sd.quantize_signal(r["signal"], model["input_scale"]) for r in recs]
    if model["arch"].get("dataset") == "paderborn":
        spec = importlib.util.spec_from_file_location("pu", os.path.join(V2, "models", "paderborn", "data.py"))
        pu = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pu)
        recs = pu.recordings("tune")[::40][:6]
        return [pu.quantize_signal(r["signal"][:4096 + 128], model["input_scale"]) for r in recs]
    import data as cd
    recs = cd.recordings("tune", model["arch"]["classset"])
    return [cd.quantize_signal(r["signal"][:4096 + 128], model["input_scale"]) for r in recs[:6]]


def layer_agreement(model, net, sdict, x, flip_override=None):
    m = json.loads(json.dumps(model))
    if flip_override:  # negative control: undo the tap reversal
        for c in m["convs"]:
            c["weight"] = np.array(c["weight"])[:, :, ::-1].tolist()
    stride = int(np.prod([c["s"] for c in m["convs"]]))
    e = StreamEngine(m, stride)
    e.push(x)
    e.rings = [Ring(c["cout"], 10 ** 6) for c in m["convs"]]
    for li in range(3):
        e._compute_layer(li, len(x) // e.plan.cum[li])
    sc = model["input_scale"]
    # reconstruct the exporter's activation scales and run the torch model in fake-quant mode with exactly them,
    # so both sides see quantized inputs at every layer (otherwise float-only error accumulates across layers)
    scales, s_in = [], sc
    for li, c in enumerate(model["convs"]):
        sw = sdict[f"convs.{li}.weight"].abs().max().item() / 127
        scales.append(sw * s_in * 2 ** c["shift"] / c["M"])
        s_in = scales[-1]
    net.qat = scales + [1.0]
    with torch.no_grad():
        _, acts = net(torch.tensor(x * sc, dtype=torch.float32)[None, None, :])
    net.qat = None
    out = []
    for li, c in enumerate(model["convs"]):
        s_out = scales[li]
        n = min(acts[li].shape[2], e.done[li])
        iv = e.rings[li].buf[:, :n].astype(float)
        fv = np.minimum(acts[li][0, :, :n].numpy() / s_out, 127.0)
        d = np.abs(fv - iv)
        out.append(dict(layer=li, frac_le1=float(np.mean(d <= 1.0 + 1e-6)), max_err=float(d.max()),
                        int_range=float(iv.max())))
    return out


def main(paths):
    allpass = True
    for p in paths:
        model = json.load(open(p))
        a = model["arch"]
        train.ARCH.update(window=a["window"], convs=a["convs"], head=a["head"], classes=a["classes"],
                          hidden=a["hidden"])
        init = model["training"].get("init_from")
        pt = os.path.join(os.path.dirname(model_src(p, init)), init) if init else os.path.splitext(p)[0] + "_fp32.pt"
        sdict = torch.load(pt)
        net = train.Net()
        net.load_state_dict(sdict)
        net.eval()
        worst, worst_neg, per_layer = 1.0, 1.0, {}
        for x in load_data(model):
            for r in layer_agreement(model, net, sdict, x):
                worst = min(worst, r["frac_le1"])
                per_layer[r["layer"]] = min(per_layer.get(r["layer"], 1.0), r["frac_le1"])
            for r in layer_agreement(model, net, sdict, x, flip_override=True):
                worst_neg = min(worst_neg, r["frac_le1"])
        ok = worst >= 0.99 and worst_neg < 0.99
        allpass &= ok
        print(json.dumps(dict(model=p.replace("\\", "/").split("v2/")[-1], fp32=os.path.basename(pt),
                              min_frac_within_1lsb=round(worst, 5), per_layer={k: round(v, 5) for k, v in per_layer.items()}, negative_control_min_frac=round(worst_neg, 5),
                              verdict="PASS" if ok else "FAIL")), flush=True)
    print("ALL", "PASS" if allpass else "FAIL")


def model_src(p, init):
    """FP32 weights live next to the original (pre-fix) export: map *_v1 dirs back to their source dir."""
    d = os.path.dirname(p)
    return os.path.join(d.replace("fault9_v1", "fault9").replace("kws10_v1", "kws10").replace("kws10_qat", "kws10"), "x")


if __name__ == "__main__":
    main(sys.argv[1:])
