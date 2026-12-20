"""PTB-XL 1.0.3 ECG data contract (G10b third domain, ADR-0037 draft).

License: CC BY 4.0. Citation required: Wagner, Strodthoff, Bousseljot, Kreiseler, Lunze, Samek, Schaeffter,
"PTB-XL, a large publicly available electrocardiography dataset", Scientific Data 7, 154 (2020); and PhysioNet
(Goldberger et al., Circulation 101(23), 2000). Data are not redistributed.
Signal: lead II of the 500 Hz records (records500/, WFDB format 16, 12 leads interleaved, 1 µV/LSB), 10 s = 5000
samples per record. int8 with a train-fit scale.
Task: diagnostic superclasses from scp_statements.csv (every diagnostic code with any likelihood maps to its
diagnostic_class). 'ecg5' keeps records with exactly one superclass; 'ecg2' is NORM-only vs records without NORM.
Split: the dataset's own patient-grouped strat_fold. 1-8 train, 9 tune, 10 test. Test sealed in code.
Downloaded files are untrusted input: run scripts that import this module with python -I.
"""
import ast
import csv
import hashlib
import os

import numpy as np

DATA_DIR = os.environ.get("FAULTV2_PTBXL", r"E:\Codex\Fault_V2_Diamond\data\ptbxl\extract"
                          r"\ptb-xl-a-large-publicly-available-electrocardiography-dataset-1.0.3")
CACHE = os.path.join(os.path.dirname(DATA_DIR), "..", "cache")
SUPER = ["NORM", "MI", "STTC", "CD", "HYP"]
CLASSSETS = {"ecg5": (SUPER, None), "ecg2": (["NORM", "ABNORMAL"], None)}
FOLDS = {"train": set(range(1, 9)), "tune": {9}, "test": {10}}
FS = 500
LEAD = "II"
HIST = 128
N_SAMPLES = 5000


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def _superclass_map():
    out = {}
    with open(os.path.join(DATA_DIR, "scp_statements.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            code = r[""] if "" in r else r[next(iter(r))]
            if r.get("diagnostic") in ("1", "1.0") and r.get("diagnostic_class"):
                out[code] = r["diagnostic_class"]
    return out


def label_of(scp_codes, classset, smap):
    sup = {smap[c] for c in scp_codes if c in smap}
    if classset == "ecg5":
        return SUPER.index(next(iter(sup))) if len(sup) == 1 else None
    if classset == "ecg2":
        if sup == {"NORM"}:
            return 0
        return 1 if sup and "NORM" not in sup else None
    raise KeyError(classset)


def read_lead(rel):
    """Read one lead of a WFDB format-16 record (header parsed here; no wfdb dependency)."""
    base = os.path.join(DATA_DIR, rel)
    with open(base + ".hea", encoding="ascii") as f:
        lines = [ln.split() for ln in f if ln.strip() and not ln.startswith("#")]
    nsig, fs, n = int(lines[0][1]), int(float(lines[0][2])), int(lines[0][3])
    sigs = lines[1:1 + nsig]
    names = [s[-1] for s in sigs]
    if fs != FS or n != N_SAMPLES or any(s[1] != "16" for s in sigs) or LEAD not in names:
        raise ValueError(f"{rel}: unexpected header fs={fs} n={n} fmt={[s[1] for s in sigs]} leads={names}")
    i = names.index(LEAD)
    gain = float(sigs[i][2].split("(")[0].split("/")[0])
    raw = np.fromfile(base + ".dat", dtype="<i2")
    if raw.size != nsig * n:
        raise ValueError(f"{rel}: {raw.size} samples, expected {nsig * n}")
    x = raw.reshape(n, nsig)[:, i].astype(np.float64)
    return x * (1000.0 / gain)  # µV


def index(split, classset="ecg5"):
    """Metadata only (no signal): list of dict(ecg_id, patient, fold, label, file)."""
    if split == "test" and os.environ.get("FAULTV2_UNSEAL_TEST") != "1":
        raise PermissionError("test split is sealed")
    smap = _superclass_map()
    out = []
    with open(os.path.join(DATA_DIR, "ptbxl_database.csv"), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if int(r["strat_fold"]) not in FOLDS[split]:
                continue
            lab = label_of(ast.literal_eval(r["scp_codes"]), classset, smap)
            if lab is None:
                continue
            out.append(dict(ecg_id=int(r["ecg_id"]), patient=int(float(r["patient_id"])), fold=int(r["strat_fold"]),
                            label=lab, file=r["filename_hr"]))
    out.sort(key=lambda d: d["ecg_id"])
    return out


def recordings(split, classset="ecg5"):
    meta = index(split, classset)
    os.makedirs(CACHE, exist_ok=True)
    cpath = os.path.join(CACHE, f"{split}_{classset}_lead{LEAD}.npz")
    if os.path.exists(cpath):
        z = np.load(cpath, allow_pickle=False)
        ids, sig = z["ids"], z["sig"]
        if list(ids) != [m["ecg_id"] for m in meta]:
            raise ValueError(f"{cpath}: cache does not match the index")
    else:
        sig = np.stack([read_lead(m["file"]) for m in meta]).astype(np.float32)
        np.savez(cpath, ids=np.array([m["ecg_id"] for m in meta]), sig=sig)
    return [dict(group=m["patient"], file=m["file"], ecg_id=m["ecg_id"], label=m["label"], signal=s.astype(np.float64))
            for m, s in zip(meta, sig)]


def input_scale(train_recs):
    v = np.concatenate([np.abs(r["signal"]) for r in train_recs])
    return float(np.percentile(v, 99.9) / 127.0)


def quantize_signal(x, scale):
    return np.clip(np.round(x / scale), -128, 127).astype(np.int64)
