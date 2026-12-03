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
# fault-only 9-class set: every file from the same 12 kHz drive-end table (no normal class, whose sampling
# rate is not stated by CWRU; see ADR-0006)
CLASSSETS = {
    "cwru4": (CLASSES, FILES),
    "fault9": (["IR007", "IR014", "IR021", "B007", "B014", "B021", "OR007@6", "OR014@6", "OR021@6"], {
        "IR007": [105, 106, 107, 108], "IR014": [169, 170, 171, 172], "IR021": [209, 210, 211, 212],
        "B007": [118, 119, 120, 121], "B014": [185, 186, 187, 188], "B021": [222, 223, 224, 225],
        "OR007@6": [130, 131, 132, 133], "OR014@6": [197, 198, 199, 200], "OR021@6": [234, 235, 236, 237]}),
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


def recordings(split, classset="cwru4"):
    if split == "test" and os.environ.get("FAULTV2_UNSEAL_TEST") != "1":
        raise PermissionError("test split is sealed during G0")
    classes, files = CLASSSETS[classset]
    out = []
    for ci, c in enumerate(classes):
        for load in SPLIT_LOADS[split]:
            fid = files[c][load]
            out.append(dict(group=f"{c}/load{load}/file{fid}", file_id=fid, label=ci, load=load,
                            signal=load_recording(fid)))
    return out


def input_scale(train_recs):
    """Float units per int8 LSB, fit on train only."""
    v = np.concatenate([np.abs(r["signal"]) for r in train_recs])
    return float(np.percentile(v, 99.9) / 127.0)


def quantize_signal(x, scale):
    return np.clip(np.round(x / scale), -128, 127).astype(np.int64)
