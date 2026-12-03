"""Speech Commands v0.02 pilot data contract (G0 second domain; not the frozen G1 benchmark).

Source: Warden, "Speech Commands" (arXiv:1804.03209), CC BY 4.0, downloaded from
storage.googleapis.com/download.tensorflow.org/data/speech_commands_v0.02.tar.gz (SHA256 in data dir).
Split: official lists. validation_list.txt -> tune, testing_list.txt -> test (sealed), others -> train.
The official lists are assigned by a hash of the speaker id, so one speaker never spans two splits; this is re-checked.
Audio 16 kHz int16 -> 8 kHz (resample_poly 1:2, fit-free) -> int8 with a train-fit scale.
Classes: 10 command words; 'unknown' and 'silence' are excluded in the pilot (stated limitation).
"""
import os

import numpy as np
import scipy.io.wavfile as wav
from scipy.signal import resample_poly

DATA_DIR = os.environ.get("FAULTV2_SPEECH", r"E:\Codex\Fault_V2_Diamond\data\speech_commands\extract")
CLASSES = ["yes", "no", "up", "down", "left", "right", "on", "off", "stop", "go"]
CLASSSETS = {"kws10": (CLASSES, None)}
FS = 8000
CLIP = 8192  # samples at 8 kHz per clip slot (1.024 s; clips are <= 1 s and zero-padded at the end)
HIST = 128   # must match models/cwru_pilot/train.py HIST


def _lists():
    def rd(n):
        with open(os.path.join(DATA_DIR, n)) as f:
            return set(l.strip() for l in f if l.strip())
    return rd("validation_list.txt"), rd("testing_list.txt")


def speaker(relpath):
    return os.path.basename(relpath).split("_nohash_")[0]


def files(split):
    if split == "test" and os.environ.get("FAULTV2_UNSEAL_TEST") != "1":
        raise PermissionError("test split is sealed during G0")
    val, test = _lists()
    out = []
    for ci, c in enumerate(CLASSES):
        for fn in sorted(os.listdir(os.path.join(DATA_DIR, c))):
            rel = f"{c}/{fn}"
            s = "tune" if rel in val else ("test" if rel in test else "train")
            if s == split:
                out.append((rel, ci))
    return out


def load_clip(rel):
    sr, x = wav.read(os.path.join(DATA_DIR, rel))
    if sr != 16000:
        raise ValueError(f"{rel}: sample rate {sr}")
    y = resample_poly(x.astype(np.float64) / 32768.0, 1, 2)
    out = np.zeros(CLIP)
    out[:min(len(y), CLIP)] = y[:CLIP]
    return out


def recordings(split, classset="kws10", cap_per_class=None):
    """Per-clip records shaped for train.make_windows: signal = HIST zeros + one CLIP slot."""
    recs = []
    per = {}
    for rel, ci in files(split):
        if cap_per_class and per.get(ci, 0) >= cap_per_class:
            continue
        per[ci] = per.get(ci, 0) + 1
        recs.append(dict(group=speaker(rel), file=rel, label=ci,
                         signal=np.concatenate([np.zeros(HIST), load_clip(rel)])))
    return recs


def streams(split, max_speakers=None):
    """Continuous evaluation streams: per speaker, that speaker's clips concatenated (sorted by path), each in
    a CLIP slot. Returns list of dict(group, signal, slot_labels)."""
    by = {}
    for rel, ci in files(split):
        by.setdefault(speaker(rel), []).append((rel, ci))
    out = []
    for spk in sorted(by)[:max_speakers]:
        clips = sorted(by[spk])
        if len(clips) < 2:
            continue
        sig = np.concatenate([load_clip(r) for r, _ in clips])
        out.append(dict(group=spk, signal=sig, slot_labels=[ci for _, ci in clips]))
    return out


def check_speaker_disjoint():
    sp = {s: {speaker(r) for r, _ in files(s)} for s in ("train", "tune")}
    val, test = _lists()
    test_sp = {speaker(r) for r in test}
    return dict(train_tune_overlap=len(sp["train"] & sp["tune"]), train_test_overlap=len(sp["train"] & test_sp),
                tune_test_overlap=len(sp["tune"] & test_sp))


def input_scale(train_recs):
    v = np.concatenate([np.abs(r["signal"][HIST:]) for r in train_recs])
    return float(np.percentile(v, 99.9) / 127.0)


def quantize_signal(x, scale):
    return np.clip(np.round(x / scale), -128, 127).astype(np.int64)


def sha256(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()
