"""G10 supplementary: cycles -> time (ADR-0024 §5). Not a registered claim; reads summary.json only.

(a) one common clock (50 MHz, the highest clock every routed SoC closed at in G8);
(b) each configuration's own achieved clock, with its source. The two are never mixed in one ratio.
Own-clock ratio base->cand = cycle ratio * f_cand / f_base.

usage: python time_tables.py <summary.json> <out.json>
"""
import json, math, sys
from collections import defaultdict

COMMON = 50.0
OWN = {  # MHz, evidence class, source
    "B0": (50.0, "ROUTED", "G8 K1_50 (1.0 SoC, board boundary); K1_75 fails"),
    "B1": (50.0, "ROUTED", "G8 K1_50"),
    "B2": (50.0, "ROUTED", "G8 K1_50"),
    "B3": (50.0, "ASSUMED", "1.0 SoC + v1_zmmul_p not routed; ADR-0018: same critical path as C-v1, so K1_50 is used"),
    "B4": (100.0, "SYNTH-OOC", "ADR-0027 §6: PicoRV32 core only, memories outside"),
    "B5P": (62.5, "SYNTH-OOC", "ADR-0027 §6: CV32E40P PULP=0 core only, 16 ns"),
    "B5": (45.45, "SYNTH-OOC", "ADR-0027 §6: CV32E40P PULP=1 core only, 22 ns"),
    "B6": (76.923, "ROUTED", "G8 K4_75 (2.0 SoC, SEQ_CERT=0)"),
    "B7": (76.923, "ROUTED", "G8 K4_75"),
    "B10": (76.923, "ROUTED", "G8 K4_75"),
    "B8": (None, "NOT_RUN", "SEQ_CERT=1 not built on the FPGA"),
    "B9": (None, "NOT_RUN", "SEQ_CERT=1 not built on the FPGA"),
}

s = json.load(open(sys.argv[1]))
res = {"rule": __doc__.strip().splitlines()[0], "common_mhz": COMMON,
       "own_clock": {k: {"mhz": v[0], "class": v[1], "source": v[2]} for k, v in OWN.items()},
       "per_hop_us": [], "own_clock_ratios": [], "geomean_own_clock": {}}
for t in s["tails"]:
    f = OWN[t["config"]][0]
    res["per_hop_us"].append({"config": t["config"], "model": t["model"], "hop": t["hop"],
                              "cycles_median": t["median"], "us_common": t["median"] / COMMON,
                              "us_own": (t["median"] / f) if f else None})
g = defaultdict(list)
for p in s["pairs"]:
    if not p.get("n_ok"):
        continue
    fb, fc = OWN[p["base"]][0], OWN[p["cand"]][0]
    r = p["median"] * fc / fb if (fb and fc) else None
    res["own_clock_ratios"].append({"base": p["base"], "cand": p["cand"], "model": p["model"], "hop": p["hop"],
                                    "cycle_ratio": p["median"], "own_clock_ratio": r})
    if r:
        g[(p["base"], p["cand"])].append(r)
for (b, c), v in g.items():
    res["geomean_own_clock"][f"{b}->{c}"] = {"n_cells": len(v), "geomean": math.exp(sum(map(math.log, v)) / len(v))}
json.dump(res, open(sys.argv[2], "w"), indent=1)
for k, v in res["geomean_own_clock"].items():
    print(f"{k:10s} n={v['n_cells']:2d} own-clock geomean {v['geomean']:.3f}")
for x in res["per_hop_us"]:
    if x["model"] == "kws10_primary_flat" and x["hop"] == 256:
        print(x["config"], f"{x['us_common']:.1f} us @50", "own:", None if x["us_own"] is None else f"{x['us_own']:.1f} us")
