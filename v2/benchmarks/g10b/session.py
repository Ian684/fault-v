"""Validate provenance before writing or resuming any cells."""
import sys
import numpy as np
from datetime import datetime, timezone

from g10b.common import REG, ROOT, git, locks, read, save, sha


def start(out, reg, streams, overhead=False, label="SIM"):
    identity = dict(locks=locks(reg), registry=sha(REG), streams=streams,
                    overhead=overhead, evidence_class="SIM", label=label)
    path = out / "meta.json"
    if path.exists():
        meta = read(path)
        if any(meta[k] != v for k, v in identity.items()):
            raise SystemExit("incompatible resume, use a new run directory")
    elif out.exists() and any(out.iterdir()):
        raise SystemExit("missing run metadata")
    else:
        save(path, dict(**identity, commit=git("rev-parse", "HEAD"), dirty=git("status", "--porcelain"),
                        command=sys.orig_argv, started=datetime.now(timezone.utc).isoformat()))


def check_streams(reg, split):
    dest = ROOT / split
    manifest = read(dest / "manifest.json")
    if manifest["models"] != locks(reg)["models"]:
        raise SystemExit("rebuild streams for current models")
    if split == "test":
        units = manifest["units"]
        if len(set(units)) != 30 or units != sorted(set(units), key=int):
            raise SystemExit("invalid patient order")
    for m in reg["models"]:
        names = [m] if split == "tune" else [f"{m}/{u}.npy" for u in units]
        for name in names:
            path = dest / (name + ".npy" if split == "tune" else name)
            if sha(path) != manifest["files"][name]:
                raise SystemExit("stream hash mismatch")
            x = np.load(path, allow_pickle=False)
            expected = 52224 if split == "tune" else 5000
            if x.shape != (expected,) or x.dtype.kind != "i" or x.min() < -128 or x.max() > 127:
                raise SystemExit("invalid quantized stream")
    return manifest


def exact(rec, key, n, epoch=None):
    return (tuple(rec.get(k) for k in ("config", "model", "hop", "unit")) == key
            and rec.get("status") == "OK" and rec.get("exact") is True
            and rec.get("hops_checked") == rec.get("hops_ok") == len(rec.get("l2", [])) == n
            and rec.get("epoch_at") == epoch and not rec.get("errors"))
