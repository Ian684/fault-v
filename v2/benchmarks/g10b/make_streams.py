"""ADR-0037 stream construction. Board coverage includes non-ecg5 records."""
import csv
import os
import re
import numpy as np
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from g10b.common import ROOT, V2, REG, read, save, sha, model, frozen
sys.path.insert(0, str(V2))
from models.ptbxl import data

NEED = 200 * 256 + 1024
data.CACHE = str(ROOT / "cache")


def tune(scale):
    parts, ids = [], []
    for r in sorted(data.recordings("tune", "ecg5"), key=lambda r: r["ecg_id"]):
        parts.append(r["signal"])
        ids.append(r["ecg_id"])
        if sum(map(len, parts)) >= NEED:
            return data.quantize_signal(np.concatenate(parts)[:NEED], scale), ids
    raise ValueError("short tune stream")


def patients(rows):
    seen = set()
    for r in sorted(rows, key=lambda r: r["ecg_id"]):
        if r["patient"] not in seen:
            seen.add(r["patient"])
            yield r
            if len(seen) == 30:
                return
    raise ValueError("fewer than 30 patients")


def board_rows():
    frozen()
    if os.environ.get("FAULTV2_UNSEAL_TEST") != "1":
        raise PermissionError("sealed")
    with open(Path(data.DATA_DIR) / "ptbxl_database.csv", encoding="utf8", newline="") as f:
        return sorted((dict(ecg_id=int(r["ecg_id"]), file=r["filename_hr"])
                       for r in csv.DictReader(f) if int(r["strat_fold"]) == 10),
                      key=lambda r: r["ecg_id"])


def build(split):
    if split not in ("tune", "test", "board"):
        raise SystemExit("expected tune, test or board")
    reg = read(REG) if split == "tune" else frozen()
    if data.sha256(Path(data.DATA_DIR) / "SHA256SUMS.txt") != reg["dataset"]["sums_sha256"]:
        raise SystemExit("unexpected PTB-XL file manifest")
    dest = ROOT / split
    dest.mkdir(parents=True, exist_ok=True)
    scales = {m: read(model(p))["input_scale"] for m, p in reg["models"].items()}
    manifest = dict(models={m: sha(model(p)) for m, p in reg["models"].items()}, files={})
    if split == "tune":
        for m, scale in scales.items():
            x, ids = tune(scale)
            np.save(dest / m, x)
            manifest["files"][m] = sha(dest / f"{m}.npy")
            print(m, len(x), ids)
        manifest["records"] = ids
    else:
        os.environ["FAULTV2_UNSEAL_TEST"] = "1"
        try:
            rows = list(patients(data.index("test", "ecg5"))) if split == "test" else board_rows()
            manifest["units"] = [str(r["ecg_id"]) for r in rows]
            if not rows or len(set(manifest["units"])) != len(rows):
                raise ValueError("empty or duplicate records")
            for r in rows:
                if not re.fullmatch(r"records500/\d{5}/\d{5}_hr", r["file"]) or not r["file"].endswith(
                        f"/{r['ecg_id']:05d}_hr"):
                    raise ValueError("unexpected record path")
                signal = data.read_lead(r["file"])
                for m, scale in scales.items():
                    path = dest / m / f"{r['ecg_id']}.npy"
                    path.parent.mkdir(exist_ok=True)
                    np.save(path, data.quantize_signal(signal, scale))
                    manifest["files"][path.relative_to(dest).as_posix()] = sha(path)
        finally:
            os.environ.pop("FAULTV2_UNSEAL_TEST", None)
    save(dest / "manifest.json", manifest)


if __name__ == "__main__":
    build(sys.argv[1])
