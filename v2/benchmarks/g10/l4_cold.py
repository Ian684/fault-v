"""G10 supplementary: L4 = cycles from reset release to the first class word (ADR-0024 §5), SIM.

Not a registered claim and not part of the hash-locked analyze.py. Read-only over the frozen run:
for every OK 2.0 record (B6-B10) it opens the run's own soc.log (record["work"]), takes the first
F3 stamp cycle + record l2[0], and checks that it matches the class word after F3, F2 and K
logits. Model images are preloaded in SIM (load excluded); the sensor feeds one word per
cycle from reset, so L4 includes filling the first window.

usage: python l4_cold.py <runs dir> <out.json> [--outs=<l4_outs.json>]
       python l4_cold.py extract <runs dir> <l4_outs.json>
The soc.log files live in gitignored work directories of the original tree. `extract` copies, per record, the OUT lines
this rule reads (stamp through class word) and the sha256 of the soc.log into a committed file; `--outs=` reads that file
instead of the logs, so a clean checkout regenerates l4_cold.json (E51, review t6 #5).
"""
import hashlib, json, os, re, sys, statistics as st

extract = sys.argv[1] == "extract"
args = [a for a in sys.argv[1:] if not a.startswith("--")][1 if extract else 0:]
d, out = args[0], args[1]
opt = {a.split("=", 1)[0][2:]: a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--") and "=" in a}
saved = json.load(open(opt["outs"], encoding="utf-8")) if "outs" in opt else None
dump = {}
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
    if saved is not None:
        if f not in saved:
            bad.append([f, "no soc.log"]); continue
        outs = [(c, int(v, 16)) for c, v in saved[f]["outs"]]
    else:
        log = os.path.join(r["work"], "soc.log")
        if not os.path.exists(log):
            bad.append([f, "no soc.log"]); continue
        text = open(log).read()
        outs = [(int(c), int(v, 16)) for c, v in re.findall(r"^OUT (\d+) ([0-9a-f]+)", text, re.M)]
    if not outs or outs[0][1] >> 24 != 0xF3:
        bad.append([f, "no stamp"]); continue
    l4 = outs[0][0] + r["l2"][0]
    model_path = model_paths.get(r["model"], r["model"])
    if model_path not in class_counts:
        with open(os.path.join(v2, model_path), encoding="utf-8") as model_file:
            class_counts[model_path] = len(json.load(model_file)["fc2"]["bias"])
    class_index = class_counts[model_path] + 2
    if extract:
        dump[f] = {"soc_log_sha256": hashlib.sha256(open(log, "rb").read()).hexdigest(),
                   "outs": [[c, format(v, "08x")] for c, v in outs[:class_index + 1]]}
    if len(outs) <= class_index or outs[1][1] >> 24 != 0xF2 or outs[class_index][0] != l4:
        bad.append([f, "log/record disagree"]); continue
    k = (r["config"], os.path.basename(os.path.dirname(r["model"])) + "/" + os.path.basename(r["model"]), r["hop"])
    cells.setdefault(k, []).append(l4)
if extract:
    json.dump(dump, open(out, "w", encoding="utf-8", newline="\n"), indent=0, sort_keys=True)
    print(len(dump), "records extracted,", len(bad), "bad"); sys.exit(1 if bad else 0)
res = {"rule": __doc__.strip().splitlines()[0], "bad": bad, "cells": [
    {"config": c, "model": m, "hop": h, "n": len(v), "median": st.median(v), "min": min(v), "max": max(v)}
    for (c, m, h), v in sorted(cells.items())]}
json.dump(res, open(out, "w"), indent=1)
print(len(res["cells"]), "cells,", len(bad), "bad")
for x in res["cells"]:
    print(f'{x["config"]:4s} {x["model"]:40s} {x["hop"]:5d} n={x["n"]:2d} median={x["median"]:.0f}')
