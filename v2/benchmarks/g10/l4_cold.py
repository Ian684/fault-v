"""G10 supplementary: L4 = cycles from reset release to the first class word (ADR-0024 §5), SIM.

Not a registered claim and not part of the hash-locked analyze.py. Read-only over the frozen run:
for every OK 2.0 record (B6-B10) it opens the run's own soc.log (record["work"]), takes the first
F3 stamp cycle + record l2[0], and checks that it matches the class word after F3, F2 and K
logits. Model images are preloaded in SIM (load excluded); the sensor feeds one word per
cycle from reset, so L4 includes filling the first window.

usage: python l4_cold.py <runs dir> <out.json>
"""
import json, os, re, sys, statistics as st

d, out = sys.argv[1], sys.argv[2]
here = os.path.dirname(os.path.abspath(__file__))
v2 = os.path.dirname(os.path.dirname(here))
with open(os.path.join(here, "registry.json"), encoding="utf-8") as registry_file:
    model_paths = json.load(registry_file)["models"]
class_counts = {}
cells, bad = {}, []
for f in sorted(os.listdir(d)):
    if not f.endswith(".json"):
        continue
    r = json.load(open(os.path.join(d, f)))
    if r["status"] != "OK" or r["config"] not in ("B6", "B7", "B8", "B9", "B10"):
        continue
    log = os.path.join(r["work"], "soc.log")
    if not os.path.exists(log):
        bad.append([f, "no soc.log"]); continue
    outs = [(int(c), int(v, 16)) for c, v in re.findall(r"^OUT (\d+) ([0-9a-f]+)", open(log).read(), re.M)]
    if not outs or outs[0][1] >> 24 != 0xF3:
        bad.append([f, "no stamp"]); continue
    l4 = outs[0][0] + r["l2"][0]
    model_path = model_paths.get(r["model"], r["model"])
    if model_path not in class_counts:
        with open(os.path.join(v2, model_path), encoding="utf-8") as model_file:
            class_counts[model_path] = len(json.load(model_file)["fc2"]["bias"])
    class_index = class_counts[model_path] + 2
    if len(outs) <= class_index or outs[1][1] >> 24 != 0xF2 or outs[class_index][0] != l4:
        bad.append([f, "log/record disagree"]); continue
    k = (r["config"], os.path.basename(os.path.dirname(r["model"])) + "/" + os.path.basename(r["model"]), r["hop"])
    cells.setdefault(k, []).append(l4)
res = {"rule": __doc__.strip().splitlines()[0], "bad": bad, "cells": [
    {"config": c, "model": m, "hop": h, "n": len(v), "median": st.median(v), "min": min(v), "max": max(v)}
    for (c, m, h), v in sorted(cells.items())]}
json.dump(res, open(out, "w"), indent=1)
print(len(res["cells"]), "cells,", len(bad), "bad")
for x in res["cells"]:
    print(f'{x["config"]:4s} {x["model"]:40s} {x["hop"]:5d} n={x["n"]:2d} median={x["median"]:.0f}')
