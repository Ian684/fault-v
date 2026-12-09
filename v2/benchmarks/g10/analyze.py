"""G10 analysis (ADR-0024). Hash-locked in registry.json before any G10 timing run; changing it needs a new ADR.

  python analyze.py order  <registry.json> <out run_order.json>
      Draw the run order of all (config, model, hop, unit) cells with seed 20261209.
  python analyze.py report <registry.json> <runs dir> <out summary.json>
      Read one JSON per run (fields below), apply ADR-0024 §6-§7 and write the summary.

Run file (one per config x model x hop x unit):
  {"config": "B10", "model": "kws10_primary_flat", "hop": 256, "unit": "<speaker id>",
   "status": "OK" | "TIMEOUT" | "ERROR" | "MISMATCH",
   "l2": [cycles per hop, in hop order], "l3": [...], "l0": [...], "macs": [...], "exact": true}
The first WARMUP hops of every run are cold; the rest are warm.
"""
import hashlib
import json
import os
import random
import sys

import numpy as np

WARMUP = 3
BOOT_DRAWS = 2000
BOOT_SEED = 20261203
ORDER_SEED = 20261209
MIN_DIFF = 0.05      # spec §8: < 5 % with a CI containing no effect is "no claimed difference"


def cells(reg):
    for c in reg["configs"]:
        for w in reg["workloads"]:
            if c["id"] in w.get("configs", [c["id"]]):
                for hop in w["hops"]:
                    for u in w["units"]:
                        yield c["id"], w["model"], hop, u


def cmd_order(reg, out):
    order = list(cells(reg))
    random.Random(ORDER_SEED).shuffle(order)
    json.dump({"seed": ORDER_SEED, "n": len(order), "order": order}, open(out, "w"), indent=1)
    print(f"{len(order)} runs -> {out}")


def load_runs(d):
    runs = {}
    for f in sorted(os.listdir(d)):
        if f.endswith(".json"):
            r = json.load(open(os.path.join(d, f)))
            runs[(r["config"], r["model"], r["hop"], r["unit"])] = r
    return runs


def unit_median(r, key="l2"):
    v = r.get(key) or []
    warm = v[WARMUP:]
    return float(np.median(warm)) if (r["status"] == "OK" and warm) else None


def paired(runs, base, cand, model, hop, units, key="l2"):
    """Per-unit ratio T_base / T_cand of warm medians; paired bootstrap over units."""
    ratios, missing = [], []
    for u in units:
        b, c = runs.get((base, model, hop, u)), runs.get((cand, model, hop, u))
        tb = unit_median(b, key) if b else None
        tc = unit_median(c, key) if c else None
        if tb is None or tc is None:
            missing.append(u)
        else:
            ratios.append(tb / tc)
    out = {"base": base, "cand": cand, "model": model, "hop": hop, "metric": key,
           "n_units": len(units), "n_ok": len(ratios), "failed_or_missing": missing}
    if not ratios:
        out["verdict_input"] = "NO_DATA"
        return out
    r = np.array(ratios)
    rng = np.random.default_rng(BOOT_SEED)
    boots = np.median(r[rng.integers(0, len(r), size=(BOOT_DRAWS, len(r)))], axis=1)
    out.update(median=float(np.median(r)), q1=float(np.percentile(r, 25)), q3=float(np.percentile(r, 75)),
               ci95=[float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
               limited=len(units) < 30 or bool(missing))
    return out


def improved(p, threshold=1.0):
    """CI excludes `threshold` from above and the median clears both the threshold and the 5 % rule."""
    if "ci95" not in p:
        return "NO_DATA"
    lo, hi = p["ci95"]
    if lo > threshold and p["median"] >= max(threshold, 1 + MIN_DIFF):
        return "SUPPORTED"
    if hi < threshold:
        return "NOT_SUPPORTED"
    return "INDETERMINATE" if threshold > 1 else ("NO_CLAIMED_DIFFERENCE" if hi >= 1 else "NOT_SUPPORTED")


def per_hop_tail(runs, cfg, model, hop, units, key="l2"):
    v = []
    for u in units:
        r = runs.get((cfg, model, hop, u))
        if r and r["status"] == "OK":
            v += r[key][WARMUP:]
    if not v:
        return None
    a = np.array(v, dtype=float)
    return {"n_hops": len(v), "median": float(np.median(a)), "p95": float(np.percentile(a, 95)), "max": float(a.max())}


def cmd_report(reg, d, out):
    runs = load_runs(d)
    prim = reg["primary"]
    units = next(w["units"] for w in reg["workloads"] if w["model"] == prim["model"])
    res = {"analysis_sha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest(),
           "n_runs": len(runs),
           "status_counts": {}, "exact_failures": [], "pairs": [], "tails": [], "rows": {}}
    for k, r in runs.items():
        res["status_counts"][r["status"]] = res["status_counts"].get(r["status"], 0) + 1
        if r["status"] == "MISMATCH" or r.get("exact") is False:
            res["exact_failures"].append(list(k))
    for w in reg["workloads"]:
        for hop in w["hops"]:
            for base, cand in reg["pairs"]:
                if all(x in w.get("configs", [x]) for x in (base, cand)):
                    res["pairs"].append(paired(runs, base, cand, w["model"], hop, w["units"]))
            for c in w.get("configs", []):
                t = per_hop_tail(runs, c, w["model"], hop, w["units"])
                if t:
                    res["tails"].append({"config": c, "model": w["model"], "hop": hop, **t})
    m, h = prim["model"], prim["hop"]
    p_r01 = paired(runs, "B6", "B10", m, h, units)
    p_r03 = paired(runs, "B7", "B10", m, h, units)
    p_r02 = paired(runs, "B10", "B9", m, h, units)
    res["rows"]["R01"] = {"pair": p_r01, "verdict": improved(p_r01, 2.0)}
    res["rows"]["R03"] = {"pair": p_r03, "verdict": improved(p_r03, 1.20)}
    res["rows"]["R02"] = {"pair": p_r02, "verdict": improved(p_r02, 1.0)}
    # MAC reduction B6 -> B10 (R05) and fed utilization (R04), primary cell
    def macs(cfg):
        v = [unit_median(runs[(cfg, m, h, u)], "macs") for u in units if (cfg, m, h, u) in runs]
        v = [x for x in v if x is not None]
        return float(np.median(v)) if v else None
    mb6, mb10 = macs("B6"), macs("B10")
    res["rows"]["R05"] = {"pair": p_r01, "mac_b6": mb6, "mac_b10": mb10,
                          "mac_reduction": (1 - mb10 / mb6) if (mb6 and mb10) else None}
    res["rows"]["R05"]["verdict"] = ("SUPPORTED" if res["rows"]["R01"]["verdict"] == "SUPPORTED"
                                     and (res["rows"]["R05"]["mac_reduction"] or 0) >= 0.40 else "NOT_SUPPORTED")
    l0 = [unit_median(runs[("B10", m, h, u)], "l0") for u in units if ("B10", m, h, u) in runs]
    l0 = [x for x in l0 if x]
    util = (mb10 / (4 * float(np.median(l0)))) if (mb10 and l0) else None
    res["rows"]["R04"] = {"fed_utilization": util,
                          "verdict_util": ("SUPPORTED" if util and util >= 0.80 else "NOT_SUPPORTED"),
                          "note": "Pareto part judged with the resource table, not here"}
    if res["exact_failures"]:
        for row in res["rows"].values():
            row["exactness_blocker"] = True
    json.dump(res, open(out, "w"), indent=1)
    print(json.dumps({k: v.get("verdict", v.get("verdict_util")) for k, v in res["rows"].items()}))


if __name__ == "__main__":
    reg = json.load(open(sys.argv[2]))
    {"order": lambda: cmd_order(reg, sys.argv[3]),
     "report": lambda: cmd_report(reg, sys.argv[3], sys.argv[4])}[sys.argv[1]]()
