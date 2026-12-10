"""G10 exactness gate, third domain (CWRU fault9): a real stream from the TUNE split only (load 2; test load 3 stays
sealed). An equal slice from the start of each of the 9 tune recordings, in class order, concatenated and quantized
with the model's input_scale (fault9_v1 flat_s1 and gap_s2 share it). Output outside the repo (raw-derived data).
Usage: python make_cwru_tune_stream.py <model.json> <out.npy> <n_samples>"""
import json
import os
import sys

import numpy as np

V2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(V2, "models", "cwru_pilot"))
import data  # noqa: E402

model = json.load(open(sys.argv[1]))
need = int(sys.argv[3])
recs = data.recordings("tune", "fault9")
per = -(-need // len(recs))
x = np.concatenate([r["signal"][:per] for r in recs])
x = data.quantize_signal(x, model["input_scale"])[:need]
np.save(sys.argv[2], x)
print(json.dumps(dict(samples=len(x), per_recording=per, recordings=[r["group"] for r in recs], scale=model["input_scale"])))
