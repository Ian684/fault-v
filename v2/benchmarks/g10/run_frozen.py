"""G10 frozen test run (ADR-0024 §6, ADR-0028 §3). Refuses to run unless registry.json is frozen and the tree is clean.

  python run_frozen.py <out dir> [--jobs=8] [--only=B10,B6] [--models=pu3_flat]

Opens the TEST split (FAULTV2_UNSEAL_TEST=1) only here. For each (config, model, hop, unit) in run_order.json order:
builds the unit stream (cached outside the repo, data/derived/test_streams/), runs run_g10.py (B6-B10) or run_v1.py
(B0-B5) and writes <out>/runs/<config>_<model>_<hop>_<unit>.json in the analyze.py format (model = registry key,
unit = unit id; for B0-B5, l2 = l3 = per-window cycles, as the 1.0 stream is preloaded). Resumable. Every unit run starts
from reset. Failures stay as records.
"""
import json
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(os.path.dirname(HERE))
REPO = os.path.dirname(V2)
CACHE = os.path.join(os.path.dirname(REPO), "data", "derived", "test_streams")
PY = sys.executable
V1 = {"B0", "B1", "B2", "B3", "B4", "B5P", "B5"}
B4_LOCK = threading.Lock()
STREAM_LOCK = threading.Lock()


def git(*a):
    return subprocess.run(["git", *a], cwd=REPO, capture_output=True, text=True).stdout.strip()


def unit_stream(reg, model_key, unit):
    """Test stream of one unit, quantized with the model's input_scale (ADR-0028 §3)."""
    mpath = os.path.join(V2, reg["models"][model_key])
    scale = json.load(open(mpath))["input_scale"]
    os.makedirs(CACHE, exist_ok=True)
    f = os.path.join(CACHE, f"{unit}_{scale:.12g}.npy")
    with STREAM_LOCK:
        if os.path.exists(f):
            return f
        os.environ["FAULTV2_UNSEAL_TEST"] = "1"
        src = reg["unit_map"][unit]
        if unit.startswith("speech"):
            sys.path.insert(0, os.path.join(V2, "models", "speech_pilot"))
            import data as d
            st = next(s for s in d.streams("test") if s["group"] == src)
            x = d.quantize_signal(st["signal"], scale)
        elif unit.startswith("pu"):
            sys.path.insert(0, os.path.join(V2, "models", "paderborn"))
            import data as d
            r = next(r for r in d.recordings("test") if r["group"] == src)   # first recording in file order
            x = d.quantize_signal(r["signal"], scale)
        else:
            sys.path.insert(0, os.path.join(V2, "models", "cwru_pilot"))
            import data as d
            r = next(r for r in d.recordings("test", "fault9") if r["group"].startswith(src.split("/")[0] + "/"))
            x = d.quantize_signal(r["signal"], scale)
        sys.path.pop(0)
        sys.modules.pop("data", None)
        np.save(f, x)
        return f


def dump(obj, f):
    """Atomic record write: a stopped run never leaves a truncated record."""
    with open(f + ".tmp", "w") as h:
        json.dump(obj, h, indent=1)
    os.replace(f + ".tmp", f)


PRE = {}
PRE_LOCK = threading.Lock()


def precheck(cfg, mpath, hop):
    """The exactness gate's own cell classification (gate.py), decided at compile time and independent of the data:
    a certified head on a GAP head is NOT_APPLICABLE; a compiler rejection is REJECTED_CAPACITY (capacity / fit)
    or REJECTED. Returns (None, "") when the cell runs. Cached per (cfg, model, hop)."""
    key = (cfg, mpath, hop)
    with PRE_LOCK:
        if key in PRE:
            return PRE[key]
    if cfg in ("B8", "B9") and json.load(open(mpath, encoding="utf-8"))["fc1"].get("input") == "frame_sum":
        res = ("NOT_APPLICABLE", "certified head: flat heads only (ADR-0026)")
    else:
        tool = os.path.join(V2, "tools", "fv2c_b7.py" if cfg == "B7" else "fv2c.py")
        tmp = os.path.join(os.environ.get("TEMP", "."), f"g10frozen_pre_{cfg}_{os.path.basename(mpath)}_{hop}_{os.getpid()}")
        r = subprocess.run([PY, tool, mpath, tmp, f"--hop={hop}"] + (["--cert=1"] if cfg in ("B8", "B9") else []),
                           capture_output=True, text=True)
        msg = (r.stdout + r.stderr).strip().splitlines()[-1] if (r.stdout + r.stderr).strip() else ""
        res = (None, "") if r.returncode == 0 else               ("REJECTED_CAPACITY" if "capacity" in msg or "fit" in msg else "REJECTED", msg)
    with PRE_LOCK:
        PRE[key] = res
    return res


RERUN, RERUN_OLD = {}, {}

def run(reg, cfg, model_key, hop, unit, out):
    f = os.path.join(out, "runs", f"{cfg}_{model_key}_{hop}_{unit}.json")
    old = None
    if os.path.exists(f):
        with open(f, encoding="utf-8") as h:
            txt = h.read()
        try:
            old = json.loads(txt)
        except ValueError:                       # truncated by a stop: keep it aside, run the cell again
            k = 0
            while os.path.exists(f"{f}.unreadable_{k}"):
                k += 1
            os.replace(f, f"{f}.unreadable_{k}")
            old = {"status": "RERUN"}
        if old.get("status") == "RERUN":
            old = None
        elif os.path.basename(f) in RERUN:          # named infrastructure failure (--rerun=<list file>): run again, keep the old record
            RERUN_OLD[f] = old
            old = None
        elif not (old.get("status") == "ERROR" and old.get("log", "").startswith("prepare: compile")):
            return
    w = next(w for w in reg["workloads"] if w["model"] == model_key)
    if cfg not in w["configs"]:
        return
    mpath = os.path.join(V2, reg["models"][model_key])
    if cfg not in V1:
        st, why = precheck(cfg, mpath, hop)
        if st:
            rec = dict(status=st, reason=why, config=cfg, model=model_key, hop=hop, unit=unit,
                       classified_by="compile-time precheck (gate.py rule, ADR-0028 §7)")
            if old or f in RERUN_OLD:
                rec["superseded_record"] = old or RERUN_OLD[f]
            dump(rec, f)
            print(cfg, model_key, hop, unit, st, why, flush=True)
            return
        if old:
            raise SystemExit(f"{f}: compile failed in the run but passes the precheck: {old.get('log')!r}")
    spath = unit_stream(reg, model_key, unit)
    n = len(np.load(spath, mmap_mode="r"))
    t0 = time.time()
    if cfg in V1:
        a = [PY, os.path.join(HERE, "run_v1.py"), cfg, mpath, str(hop), spath, "10" if cfg == "B0" else "200", f,
             f"--unit={unit}_{model_key}", "--max-cycles=2000000000"] + (["--b2-l=" + reg["b2_l"][f"{model_key}_{hop}"]] if cfg == "B2" else [])
    else:
        nh = n // hop if unit.startswith("speech") else min(200, n // hop)
        a = [PY, os.path.join(HERE, "run_g10.py"), cfg, mpath, str(hop), spath, str(nh), f, f"--unit={unit}"]
    if cfg == "B4":
        with B4_LOCK:
            r = subprocess.run(a, capture_output=True, encoding="utf-8", errors="replace")
    else:
        r = subprocess.run(a, capture_output=True, encoding="utf-8", errors="replace")
    if not os.path.exists(f):
        log = (r.stdout + r.stderr)[-3000:]
        dump(dict(status="REJECTED_CAPACITY" if ("region overflow" in log or "over capacity" in log) else "ERROR", log=log), f)
    rec = json.load(open(f))
    rec.update(config=cfg, model=model_key, hop=hop, unit=unit, wall_s=round(time.time() - t0), stream_samples=n)
    if f in RERUN_OLD:
        rec.update(superseded_record=RERUN_OLD[f], rerun_reason=RERUN[os.path.basename(f)])
    if cfg in V1 and rec.get("hops"):
        cyc = [h["cycles"] for h in rec["hops"]]
        rec.update(l2=cyc, l3=cyc, exact=rec["status"] == "OK", l2_definition="per-window cycles (preloaded stream)")
    dump(rec, f)
    print(cfg, model_key, hop, unit, rec.get("status"), rec.get("hops_ok"), "/", rec.get("hops_checked"),
          rec["wall_s"], "s", flush=True)


def main():
    out = sys.argv[1]
    opt = {a.split("=")[0][2:]: a.split("=", 1)[1] for a in sys.argv[2:] if "=" in a}
    reg = json.load(open(os.path.join(HERE, "registry.json")))
    if not reg.get("frozen"):
        raise SystemExit("registry not frozen")
    dirty = git("status", "--porcelain", "--untracked-files=no")
    if dirty:
        raise SystemExit("tree not clean:\n" + dirty)
    os.makedirs(os.path.join(out, "runs"), exist_ok=True)
    meta = os.path.join(out, "meta.json")
    if not os.path.exists(meta):
        json.dump(dict(what="G10 frozen test run (ADR-0024, ADR-0028)", commit=git("rev-parse", "HEAD"), dirty=[],
                       command=" ".join(sys.argv), started_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                       evidence_class="SIM", registry_frozen_at=reg["frozen_at_commit"]), open(meta, "w"), indent=1)
    order = json.load(open(os.path.join(HERE, "run_order.json")))["order"]
    if "rerun" in opt:                   # lines "<record file name> <reason>"; listed records are run again (ADR-0028 §7)
        for ln in open(opt["rerun"], encoding="utf-8"):
            if ln.strip():
                k, why = ln.strip().split(" ", 1)
                RERUN[k] = why
    only = set(opt["only"].split(",")) if "only" in opt else None
    mods = set(opt["models"].split(",")) if "models" in opt else None
    order = [o for o in order if (not only or o[0] in only) and (not mods or o[1] in mods)]
    for o in order:                                                  # build streams once, serially
        unit_stream(reg, o[1], o[3])
    with ThreadPoolExecutor(int(opt.get("jobs", 8))) as ex:
        list(ex.map(lambda o: run(reg, *o, out), order))
    print("DONE", len(order), "cells")


if __name__ == "__main__":
    main()
