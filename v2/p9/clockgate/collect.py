"""Power of the plain and the gated netlist from their gate-level runs, and one receipt for the item.
python -B v2/p9/clockgate/collect.py <gls receipts: cg0 start 0, cg0 start 1, cg8 start 0, cg8 start 1>   (after all.sh and gls.py)
The power uses the runs that start at 0."""
from concurrent.futures import ThreadPoolExecutor
import json, re, shutil, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common
HERE = Path(__file__).resolve().parent; V2 = HERE.parents[1]; WORK = "/home/anton/fv2_p9/clockgate"
W = Path("//wsl.localhost/Ubuntu-D" + WORK)
runs = dict(zip(("cg0.0", "cg0.1", "cg8.0", "cg8.1"), (Path(a).resolve() for a in sys.argv[1:5])))
gls = {n: runs[n + ".0"] for n in ("cg0", "cg8")}


def digest(p): return common.sha(p)


def power(job):
    name, window = job
    common.wsl(HERE / "sta.sh", common.wslpath(V2), WORK, name, window, common.wslpath(gls[name] / f"{window}.pins.saif.gz"), timeout=600)
    t = (W / f"{name}.{window}.power").read_text()
    row = lambda k: [float(x) for x in re.search(rf"^{k} +([\d.e+-]+) +([\d.e+-]+) +([\d.e+-]+) +([\d.e+-]+)", t, re.M).groups()]
    out = {k.lower(): dict(zip(("internal_w", "switching_w", "leakage_w", "total_w"), row(k))) for k in ("Sequential", "Combinational", "Clock", "Macro", "Total")}
    out["annotation"] = re.findall(r"^(?:un)?annotated +\d+", t, re.M)
    return out


jobs = [(n, w) for n in gls for w in ("active", "idle")]
with ThreadPoolExecutor(4) as ex: pw = dict(zip([f"{n}.{w}" for n, w in jobs], ex.map(power, jobs)))
res = {"power": pw, "saving": {}, "synthesis": {}, "gls": {}}
for w in ("active", "idle"):
    a, b = pw[f"cg0.{w}"], pw[f"cg8.{w}"]
    no_ram = lambda x: x["total"]["total_w"] - x["macro"]["total_w"]
    res["saving"][w] = {"total": 1 - b["total"]["total_w"] / a["total"]["total_w"], "without_sram": 1 - no_ram(b) / no_ram(a)}
for n in ("ref", "cg0", "cg4", "cg8", "cg16"):
    s, t = (W / f"{n}.stat").read_text(), (W / f"{n}.sta").read_text()
    res["synthesis"][n] = {"area_um2": float(re.search(r"Chip area for module.*: ([\d.]+)", s)[1]), "gating_cells": int((re.search(r"(\d+) +\S+ +sky130_fd_sc_hd__dlclkp_4", s) or [0, 0])[1]),
                           "worst_setup_ns": float(re.search(r"slack max ([\d.-]+)", t)[1]), "worst_hold_ns": float(re.search(r"slack min ([\d.-]+)", t)[1])}
for n, r in runs.items():
    meta = json.loads((r / "meta.json").read_text()); assert meta["flop_start"] == int(n[-1]) and digest(W / f"{n[:3]}.sta.v") in json.dumps(meta), (n, "another netlist or start value")
    res["gls"][n] = {"receipt": r.name, **json.loads((r / "check.json").read_text())}
res["proof"] = {}
for a, b, d in (("cg0", "cg8", "proof_cg8"), ("ref", "cg0", "proof_cg0")):
    cec, bad = ((W / d / f"{k}.cec").read_text() for k in ("gated", "gated_bad")); outs = len((W / d / "names.txt").read_text().split("\n")) - 1
    res["proof"][f"{a} = {b}"] = {"outputs": outs, "equivalent": "Networks are equivalent" in cec and len(re.findall(rf"/ *{outs} ", cec)) == 2, "control_found": "NOT EQUIVALENT" in bad}
same = all(g[k] == res["gls"]["cg0.0"][k] for g in res["gls"].values() for k in ("words", "hops", "classes", "class_cycles"))
gated = [v for k, v in res["synthesis"].items() if k.startswith("cg") and k != "cg0"]
res["verdict"] = {"same_outputs_and_cycles": same, "pass": bool(all(p["equivalent"] and p["control_found"] for p in res["proof"].values()) and same and all(g["ok"] for g in res["gls"].values())
                   and all(min(g["worst_setup_ns"], g["worst_hold_ns"]) >= 0 for g in gated) and all(s["total"] > 0 for s in res["saving"].values()))}
root = common.receipt("clockgate", [HERE / f for f in ("synth.sh", "sta.sh", "sta.tcl", "cut.py", "prove.sh", "all.sh", "gls.py", "collect.py")], "SYNTH",
                      netlists={n: digest(W / f"{n}.sta.v") for n in ("cg0", "cg8")})
for f in ("inputs.sha256", "outputs.sha256", *(f"{n}.{e}" for n in ("ref", "cg0", "cg4", "cg8", "cg16") for e in ("ys", "stat", "sta")), *(f"{a}.{b}.power" for a, b in jobs)): shutil.copy(W / f, root / f)
for d in ("proof_cg8", "proof_cg0"):
    for k in ("gated", "gated_bad"): (root / f"{d}.{k}.cec").write_text("\n".join(l[:400] for l in (W / d / f"{k}.cec").read_text().splitlines()) + "\n")
ok = common.finish(root, res); print(json.dumps(res, indent=1)); sys.exit(not ok)
