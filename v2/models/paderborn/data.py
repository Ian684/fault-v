"""Paderborn KAt-DataCenter bearing data contract (formal secondary domain, ADR-0012).

License: CC BY-NC 4.0 ("Non-commercial academic use of the data is permitted"); citation required:
Lessmeier, Kimotho, Zimmer, Sextro, PHME 2016. Data are not redistributed.
Signal: Y['vibration_1'] (256001 samples per 4 s file -> 64 kHz, derived from the 4 kHz channel length 16001),
resampled 64 kHz -> 16 kHz (resample_poly 1:4, fit-free), int8 with a train-fit scale.
Task: 3 classes (healthy K00x, outer-race real damage KAxx, inner-race real damage KIxx).
Groups = bearings. Split fixed BEFORE any training (pre-registered here, 2026-12-03); test sealed in code.
"""
import hashlib
import os

import numpy as np
import scipy.io as sio
from scipy.signal import resample_poly

DATA_DIR = os.environ.get("FAULTV2_PADERBORN", r"E:\Codex\Fault_V2_Diamond\data\paderborn\extract")
CACHE = os.path.join(os.path.dirname(DATA_DIR), "cache16k")
CLASSES = ["healthy", "outer_race", "inner_race"]
CLASSSETS = {"pu3": (CLASSES, None)}
LABEL = {"K0": 0, "KA": 1, "KI": 2}
SPLIT = {
    "train": ["K001", "K002", "K003", "KA04", "KA15", "KI04", "KI14"],
    "tune": ["K004", "KA16", "KI16"],
    "test": ["K005", "K006", "KA22", "KA30", "KI18", "KI21"],
}
CONDITIONS = ["N15_M07_F10", "N09_M07_F10", "N15_M01_F10", "N15_M07_F04"]
FS_IN, FS = 64000, 16000
HIST = 128


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def load_file(path):
    d = sio.loadmat(path, squeeze_me=False)
    key = [k for k in d if not k.startswith("__")][0]
    Y = d[key]["Y"][0, 0]
    ch = {str(Y[0, i]["Name"][0]): Y[0, i]["Data"][0] for i in range(Y.shape[1])}
    if "vibration_1" not in ch or "force" not in ch:
        raise KeyError(f"{path}: channels {sorted(ch)}")
    x = ch["vibration_1"].astype(np.float64)
    # 64 kHz for vibration and motor currents: Lessmeier et al., PHME 2016, p. 7 ("sampling rate of 64 kHz").
    # File durations vary (survey of all 1,280 files: 3.9-4.7 s); vibration must stay sample-synchronous with phase current 1.
    if len(x) != len(ch["phase_current_1"]) or not 250000 <= len(x) <= 310000:
        raise ValueError(f"{path}: vibration length {len(x)} vs current {len(ch['phase_current_1'])}")
    return resample_poly(x, 1, 4)


def recordings(split, classset="pu3"):
    if split == "test" and os.environ.get("FAULTV2_UNSEAL_TEST") != "1":
        raise PermissionError("test split is sealed")
    os.makedirs(CACHE, exist_ok=True)
    out = []
    for b in SPLIT[split]:
        cpath = os.path.join(CACHE, b + ".npz")
        if os.path.exists(cpath):
            z = np.load(cpath, allow_pickle=False)
            names, sigs = list(z["names"]), [z[f"s{i}"] for i in range(len(z["names"]))]
        else:
            files = sorted(f for f in os.listdir(os.path.join(DATA_DIR, b)) if f.endswith(".mat"))
            names = files
            sigs = [load_file(os.path.join(DATA_DIR, b, f)) for f in files]
            np.savez(cpath, names=np.array(names), **{f"s{i}": s for i, s in enumerate(sigs)})
        for n, s in zip(names, sigs):
            cond = "_".join(str(n).split("_")[:3])
            out.append(dict(group=b, file=str(n), condition=cond, label=LABEL[b[:2]], signal=s))
    return out


def input_scale(train_recs):
    v = np.concatenate([np.abs(r["signal"]) for r in train_recs])
    return float(np.percentile(v, 99.9) / 127.0)


def quantize_signal(x, scale):
    return np.clip(np.round(x / scale), -128, 127).astype(np.int64)
