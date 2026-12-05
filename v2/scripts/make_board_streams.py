"""G8 (E38): real HELD-OUT input streams for the board runs.

The G1 test split was frozen and evaluated once (ADR-0014, commits 120ffe9 / 5d4b261). The board runs use it only to
check that the board computes exactly what the frozen INT8 model computes (oracle equality); nothing is tuned on it
and accuracy is not reported here (that is G10, E48). Opening the split needs FAULTV2_UNSEAL_TEST=1, which this
script sets for its own process only.

  python make_board_streams.py speech <model.json> <hop> <n_hops> <out.npy>
      Speech Commands test speakers, all clips of each speaker in file order, concatenated (one 8,192-sample slot
      per clip), quantized with the model's input_scale. Stops after n_hops * hop samples.

Writes <out.npy> (int8 samples, outside the repo: raw-derived audio is not committed) and <out>.json: sample count,
hops (= board windows), speakers, clips, label histogram of the clips covered, and the overlap rule (consecutive
windows share history: a hop is one new window position, not an independent sample; speakers are the independent
units).
"""
import collections
import hashlib
import json
import os
import sys

import numpy as np

V2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def speech(model_path, hop, n_hops, out):
    os.environ["FAULTV2_UNSEAL_TEST"] = "1"
    sys.path.insert(0, os.path.join(V2, "models", "speech_pilot"))
    import data  # noqa: E402
    model = json.load(open(model_path))
    need = hop * n_hops
    parts, labels, speakers = [], [], []
    for st in data.streams("test"):
        parts.append(st["signal"]); labels += st["slot_labels"]; speakers.append(st["group"])
        if sum(len(p) for p in parts) >= need:
            break
    x = data.quantize_signal(np.concatenate(parts), model["input_scale"])
    if len(x) < need:
        raise SystemExit(f"test split has only {len(x)} samples ({len(x) // hop} hops) < {n_hops} hops requested")
    x = x[:need].astype(np.int8)
    np.save(out, x)
    meta = dict(domain="speech kws10 (Speech Commands, CC BY 4.0)", split="test (frozen G1, ADR-0014)",
                model=os.path.relpath(model_path, V2).replace("\\", "/"),
                model_sha256=hashlib.sha256(open(model_path, "rb").read()).hexdigest(),
                input_scale=model["input_scale"], hop=hop, samples=int(len(x)), hops=n_hops,
                speakers=len(speakers), clips=len(labels), clip_samples=data.CLIP,
                clip_label_hist=dict(sorted(collections.Counter(int(c) for c in labels).items())),
                stream_sha256=hashlib.sha256(x.tobytes()).hexdigest(),
                independence="windows overlap (receptive field > hop); speakers are the independent units; "
                             "each board window is one new hop position over real held-out audio, no window repeated")
    json.dump(meta, open(out[:-4] + ".json", "w"), indent=1)
    print(json.dumps({k: meta[k] for k in ("samples", "hops", "speakers", "clips", "stream_sha256")}))


if __name__ == "__main__":
    if sys.argv[1] == "speech":
        speech(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
    else:
        raise SystemExit("domain: speech")
