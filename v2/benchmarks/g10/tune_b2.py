"""G10 B2 threshold tuning per (model, hop) on TUNE streams (ADR-0027 §5 amendment in ADR-0028 §2.5).

  python tune_b2.py <out dir> [--jobs=6]

Candidates L1,L2,LF (words; 0 = never use the 1.0 accelerator, 1 = always): the ADR-0027 §5 set, applied to every
registered Paderborn and fault9 cell. The fastest candidate by warm median cycles per hop among EXACT runs wins; ties go
to the earlier candidate. Every run is also an exactness check (class and all logits vs the oracle on every hop), so the
winning run is the B2 gate record of its cell. Writes <out>/<model>_<hop>_<L>.json, <out>/choice.json, <out>/meta.json.
"""
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from gate import MODELS, DATA, V2, PY, git  # noqa: E402

CANDS = ["1,1,1", "0,0,0", "0,1,1", "1,0,1", "1,1,0", "8,8,8", "16,16,16", "32,32,32"]
CELLS = [(m, h) for m in ("pu3_flat", "pu3_gap", "f9_flat", "f9_gap") for h in MODELS[m][2]]


def run(m, h, L, out):
    f = os.path.join(out, f"{m}_{h}_{L.replace(',', '-')}.json")
    if not os.path.exists(f):
        mpath, stream = MODELS[m][:2]
        r = subprocess.run([PY, os.path.join(HERE, "run_v1.py"), "B2", os.path.join(V2, mpath), str(h),
                            os.path.join(DATA, stream), "200", f, f"--unit=tuneb2_{m}_{L.replace(',', '-')}",
                            f"--b2-l={L}", "--max-cycles=2000000000"], capture_output=True, text=True)
        if not os.path.exists(f):
            json.dump(dict(status="RUNNER_FAILED", log=(r.stdout + r.stderr)[-2000:]), open(f, "w"), indent=1)
        rec = json.load(open(f))
        print(m, h, L, rec.get("status"), rec.get("hops_ok"), "/", rec.get("hops_checked"), rec.get("l3_med"), flush=True)
    return m, h, L, json.load(open(f))


def main():
    out = sys.argv[1]
    opt = {a.split("=")[0][2:]: a.split("=", 1)[1] for a in sys.argv[2:] if "=" in a}
    os.makedirs(out, exist_ok=True)
    meta = os.path.join(out, "meta.json")
    if not os.path.exists(meta):
        json.dump(dict(what="G10 B2 per-cell threshold tuning on tune streams (ADR-0028 §2.5)", commit=git("rev-parse", "HEAD"),
                       dirty=git("status", "--porcelain", "--untracked-files=no").splitlines(), command=" ".join(sys.argv),
                       started_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), evidence_class="SIM",
                       candidates=CANDS), open(meta, "w"), indent=1)
    jobs = [(m, h, L) for m, h in CELLS for L in CANDS]
    with ThreadPoolExecutor(int(opt.get("jobs", 6))) as ex:
        res = list(ex.map(lambda j: run(*j, out), jobs))
    choice, table = {}, {}
    for m, h in CELLS:
        rows = [(L, r) for mm, hh, L, r in res if (mm, hh) == (m, h)]
        table[f"{m}_{h}"] = {L: (r.get("l3_med") if r.get("status") == "OK" else r.get("status")) for L, r in rows}
        ok = [(r["l3_med"], CANDS.index(L), L) for L, r in rows if r.get("status") == "OK" and r.get("l3_med")]
        choice[f"{m}_{h}"] = min(ok)[2] if ok else None
    json.dump(dict(choice=choice, table=table), open(os.path.join(out, "choice.json"), "w"), indent=1)
    print(json.dumps(choice, indent=1))


if __name__ == "__main__":
    main()
