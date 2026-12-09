"""G10 exactness gate: real Paderborn stream from the TUNE split only (test stays sealed): tune recordings in file order,
concatenated, quantized with the frozen model's input_scale; output outside the repo (raw-derived data is not committed).
Usage: python make_pu_tune_stream.py <model.json> <out.npy> <n_samples>"""
import json
import os
import sys

import numpy as np

V2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(V2, "models", "paderborn"))
import data  # noqa: E402

model = json.load(open(sys.argv[1]))
need = int(sys.argv[3])
parts, used = [], []
for r in data.recordings("tune"):
    parts.append(r["signal"]); used.append(r["file"])
    if sum(len(p) for p in parts) >= need:
        break
x = data.quantize_signal(np.concatenate(parts), model["input_scale"])[:need]
np.save(sys.argv[2], x)
print(json.dumps(dict(samples=len(x), recordings=used, scale=model["input_scale"])))
