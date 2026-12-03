"""Per-clip INT8 vs FP32 accuracy on identical quantized inputs (speech tune split, zero history).

Separates quantization loss from streaming effects. INT8 path = v2/runtime stream engine + integer head (same code as
the pilots). Usage: python int8_check.py model.json [model.json ...]
"""
import importlib.util
import json
import os
import sys

import numpy as np

V2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(V2, "runtime")]
from stream_sim import CertifiedHead, StreamEngine, relu_rq  # noqa: E402

spec = importlib.util.spec_from_file_location("sd", os.path.join(V2, "models", "speech_pilot", "data.py"))
sd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sd)


def int8_class(m, hd, frames):
    if m["fc1"].get("input") == "frame_sum":
        W1 = np.array(m["fc1"]["weight"], dtype=np.int64)
        h = relu_rq(np.array(m["fc1"]["bias"], dtype=np.int64) + W1 @ frames.sum(axis=1), m["fc1"]["M"], m["fc1"]["shift"])
        return int(np.argmax(np.array(m["fc2"]["bias"]) + np.array(m["fc2"]["weight"]) @ h))
    return hd.full(frames)[0]


def main(paths):
    recs = sd.recordings("tune")
    for p in paths:
        m = json.load(open(p))
        hd = None if m["fc1"].get("input") == "frame_sum" else CertifiedHead(m)
        ok = 0
        n = 0
        for r in recs:
            x = sd.quantize_signal(r["signal"], m["input_scale"])
            e = StreamEngine(m, int(np.prod([c["s"] for c in m["convs"]])))
            e.push(x)
            S = int(np.prod([c['s'] for c in m['convs']]))
            fr, _ = e.frames_for_window((len(x) // S) * S - 1)  # same last frame as the torch model
            ok += int(int8_class(m, hd, fr) == r["label"])
            n += 1
        t = m["training"]
        print(json.dumps(dict(model=os.path.basename(p), clips=n, int8_per_clip_acc=round(ok / n, 4),
                              fp32_acc=round(t["tune_fp32_acc"], 4), fakequant_acc=t.get("tune_fakequant_acc"),
                              input_pct=t.get("input_pct"), qat_epochs=t.get("qat_epochs"))), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
