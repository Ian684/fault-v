"""ADR-0037 SIM analysis. No board inference and no LAB11 verdict inputs."""
import statistics
import numpy as np
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from g10 import analyze as g10
from g10b.common import ROOT, cells, frozen, read, save
from g10b.session import exact, start, check_streams


def verdict(pair):
    if pair["n_ok"] != 30:
        return "NOT_SUPPORTED"
    lo, hi = pair["ci95"]
    joint = pair["base"] == "B7"
    if joint and lo < 1.2 < hi:
        return "INDETERMINATE"
    if g10.improved(pair) == "SUPPORTED" and pair["median"] >= (1.2 if joint else 2):
        return "SUPPORTED"
    return "NOT_SUPPORTED"


def report(reg, units, records):
    valid, failed, tails, pairs, rows = {}, [], [], [], {}
    for cfg, m, h in cells(reg):
        warm, cold = [], []
        for u in units:
            key = cfg, m, h, u
            r = records.get(key, {})
            if not exact(r, key, 5000 // h) or not all(x > 0 for x in r["l2"]):
                failed.append(dict(key=key, status=r.get("status", "MISSING")))
                continue
            valid[key] = r
            cold.append(r["l2"][:g10.WARMUP])
            warm.extend(r["l2"][g10.WARMUP:])
        if warm:
            tail = g10.per_hop_tail(valid, cfg, m, h, units)
            tails.append(dict(config=cfg, model=m, hop=h, cold_medians=np.median(cold, axis=0).tolist(),
                              q1=float(np.percentile(warm, 25)), q3=float(np.percentile(warm, 75)), **tail))
    means = {}
    for base, name in (("B6", "G10b-R"), ("B7", "G10b-J")):
        values = []
        for m in reg["models"]:
            for h in reg["hops"]:
                p = g10.paired(valid, base, "B10", m, h, units)
                p["improvement"] = p["n_ok"] == 30 and g10.improved(p) == "SUPPORTED"
                pairs.append(p)
                if p["n_ok"] == 30:
                    values.append(p["median"])
                if (m, h) == (reg["primary"]["model"], reg["primary"]["hop"]):
                    rows[name] = dict(pair=p, verdict=verdict(p))
        means[base] = (statistics.geometric_mean(values)
                       if len(values) == len(reg["models"]) * len(reg["hops"]) else None)
    return dict(evidence_class="SIM", rows=rows, pairs=pairs, failures=failed, tails=tails,
                geometric_means=means, board="NOT_RUN")


def main():
    reg = frozen()
    out = ROOT / "frozen"
    meta = read(out / "meta.json")
    streams = check_streams(reg, "test")
    start(out, reg, streams, meta["overhead"])
    records = {}
    for cfg, m, h in cells(reg):
        for u in streams["units"]:
            path = out / "runs" / f"{cfg}_{m}_{h}_{u}.json"
            if path.exists():
                r = read(path)
                if r["stream_sha256"] != streams["files"][f"{m}/{u}.npy"]:
                    raise SystemExit(f"wrong stream: {path}")
                records[cfg, m, h, u] = r
    result = report(reg, streams["units"], records)
    result["lab11_records"] = sum("lab11" in r for r in records.values())
    save(out / "summary.json", result)
    print(result["rows"])


if __name__ == "__main__":
    main()
