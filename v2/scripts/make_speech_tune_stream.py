"""Real speech stream for streaming/certificate tests: tune split only (test stays sealed), first speakers' clips
concatenated, quantized with the frozen model's input_scale. Output stays outside the repo (dataset license: CC BY 4.0
allows it, but raw-derived audio is not committed). Usage: python make_speech_tune_stream.py <model.json> <out.npy> <n>"""
import json
import os
import sys

import numpy as np

V2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(V2, "models", "speech_pilot"))
import data  # noqa: E402

model = json.load(open(sys.argv[1]))
need = int(sys.argv[3])
parts, labels, used = [], [], []
for st in data.streams("tune"):
    parts.append(st["signal"]); labels += st["slot_labels"]; used.append(st["group"])
    if sum(len(p) for p in parts) >= need:
        break
x = data.quantize_signal(np.concatenate(parts), model["input_scale"])[:need]
np.save(sys.argv[2], x)
print(json.dumps(dict(samples=len(x), speakers=used, clips=len(labels), scale=model["input_scale"])))
