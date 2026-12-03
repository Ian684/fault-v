"""CWRU pilot data contract (G0 pilot only; not the frozen G1 benchmark).

Groups = recordings. Each class has one recording per motor load (0-3 HP).
Split by recording BEFORE windowing: train = loads {0,1}, tune = load {2},
test = load {3} (sealed: never read in G0).
"""
import hashlib
import os

import numpy as np
import scipy.io as sio

DATA_DIR = os.environ.get("FAULTV2_CWRU", r"E:\Codex\Fault_V2_Diamond\data\cwru")
CLASSES = ["normal", "IR007", "B007", "OR007@6"]
# file id per (class, load HP); 12 kHz drive-end files from the CWRU Bearing Data Center
FILES = {
    "normal": [97, 98, 99, 100],
    "IR007": [105, 106, 107, 108],
    "B007": [118, 119, 120, 121],
    "OR007@6": [130, 131, 132, 133],
}
SPLIT_LOADS = {"train": [0, 1], "tune": [2], "test": [3]}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_recording(file_id):
    d = sio.loadmat(os.path.join(DATA_DIR, f"{file_id}.mat"))
    key = f"X{file_id:03d}_DE_time"
    if key not in d:  # never guess another channel
        raise KeyError(f"{file_id}.mat has no {key}; keys={sorted(d)}")
    return d[key][:, 0].astype(np.float64)


def recordings(split):
    if split == "test" and os.environ.get("FAULTV2_UNSEAL_TEST") != "1":
        raise PermissionError("test split is sealed during G0")
    out = []
    for ci, c in enumerate(CLASSES):
        for load in SPLIT_LOADS[split]:
            fid = FILES[c][load]
            out.append(dict(group=f"{c}/load{load}/file{fid}", file_id=fid, label=ci, load=load,
                            signal=load_recording(fid)))
    return out


def input_scale(train_recs):
    """Float units per int8 LSB, fit on train only."""
    v = np.concatenate([np.abs(r["signal"]) for r in train_recs])
    return float(np.percentile(v, 99.9) / 127.0)


def quantize_signal(x, scale):
    return np.clip(np.round(x / scale), -128, 127).astype(np.int64)
