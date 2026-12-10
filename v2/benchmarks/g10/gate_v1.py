"""G10 stage-2 exactness gate for the 1.0-platform and external baselines (ADR-0027 §3, ADR-0028): B0-B5 on every
registered Paderborn and fault9 cell, tune streams only. Each run starts from reset (no EPOCH on 1.0, ADR-0027 §3.3);
the stream holds as many hops as fit in DMEM (at most 200; B0 at most 10, ADR-0027 §4). Class and all logits must match
the oracle on every hop. Resumable: cells with a result are skipped.

  python gate_v1.py <out dir> [--only=B0,B1] [--jobs=6]

Writes <out>/<cell>.json (run_v1 records), <out>/gate.json and <out>/meta.json. B4 runs one at a time (shared args file).
"""
import json
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from gate import MODELS, DATA, V2, PY, git  # noqa: E402

CONFIGS = ["B1", "B2", "B3", "B4", "B5P", "B5", "B0"]
V1_MODELS = ["pu3_flat", "pu3_gap", "f9_flat", "f9_gap"]          # speech is REJECTED_CAPACITY on 1.0 (ADR-0027 §2)
B2_L = "1,1,1"                                                   # frozen (ADR-0027 §5)
B4_LOCK = threading.Lock()


def run(cfg, name, mpath, stream, hop, out):
    cell = f"{cfg}_{name}_{hop}"
    f = os.path.join(out, cell + ".json")
    if not os.path.exists(f):
        a = [PY, os.path.join(HERE, "run_v1.py"), cfg, os.path.join(V2, mpath), str(hop), os.path.join(DATA, stream),
             "10" if cfg == "B0" else "200", f, f"--unit=gate_{name}", "--max-cycles=2000000000"]
        if cfg == "B2":
            a.append(f"--b2-l={B2_L}")
        t0 = time.time()
        if cfg == "B4":
            with B4_LOCK:
                r = subprocess.run(a, capture_output=True, text=True)
        else:
            r = subprocess.run(a, capture_output=True, text=True)
        if not os.path.exists(f):
            json.dump(dict(config=cfg, status="RUNNER_FAILED", log=(r.stdout + r.stderr)[-3000:]), open(f, "w"), indent=1)
        rec = json.load(open(f)); rec["wall_s"] = round(time.time() - t0); json.dump(rec, open(f, "w"), indent=1)
        print(cell, rec.get("status"), rec.get("hops_ok"), "/", rec.get("hops_checked"), rec["wall_s"], "s", flush=True)
    rec = json.load(open(f))
    return dict(cell=cell, status=rec.get("status"), hops_ok=rec.get("hops_ok"), hops_checked=rec.get("hops_checked"))


def main():
    out = sys.argv[1]
    opt = {a.split("=")[0][2:]: a.split("=", 1)[1] for a in sys.argv[2:] if "=" in a}
    only = opt["only"].split(",") if "only" in opt else CONFIGS
    os.makedirs(out, exist_ok=True)
    meta = os.path.join(out, "meta.json")
    if not os.path.exists(meta):
        json.dump(dict(what="G10 stage-2 exactness gate, B0-B5 (ADR-0027, ADR-0028)", commit=git("rev-parse", "HEAD"),
                       dirty=git("status", "--porcelain", "--untracked-files=no").splitlines(),
                       command=" ".join(sys.argv), started_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                       evidence_class="SIM", b2_l=B2_L), open(meta, "w"), indent=1)
    jobs = [(c, n, *MODELS[n][:2], h) for c in CONFIGS if c in only for n in V1_MODELS for h in MODELS[n][2]]
    with ThreadPoolExecutor(int(opt.get("jobs", 6))) as ex:
        summary = list(ex.map(lambda j: run(*j, out), jobs))
    json.dump(summary, open(os.path.join(out, "gate.json"), "w"), indent=1)
    bad = [s for s in summary if s["status"] not in ("OK", "REJECTED_CAPACITY")]
    print("GATE", "PASS" if not bad else "FAIL", len(summary), "cells;", len(bad), "not ok")


if __name__ == "__main__":
    main()
