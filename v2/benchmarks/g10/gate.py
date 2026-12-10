"""G10 stage-2 exactness gate (ADR-0024 §4): every 2.0 configuration x model x hop on TUNE streams, >= 200 hops, with a
stream restart (EPOCH) at hop 100; every run starts from reset. Resumable: cells with a result are skipped.

  python gate.py <out dir> [--hops=200] [--only=B7,B10] [--models=f9_flat,f9_gap]

Writes <out>/<cell>.json (run_g10 records), <out>/gate.json (summary) and <out>/meta.json (commit, dirty, command).
Cells the compiler rejects (capacity) or that do not apply (certified head on a GAP head) are recorded as such.
"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(os.path.dirname(HERE))
REPO = os.path.dirname(V2)
DATA = os.path.join(os.path.dirname(REPO), "data", "derived")
PY = sys.executable

MODELS = {  # frozen models (freeze_g1.json, freeze_g1_pu.json) -> tune stream, hops
    "kws10_primary_flat": ("models/speech_pilot/kws10_c/model_flat_s1.json", "speech_tune_stream_420k.npy", [256, 512, 1024, 2048]),
    "kws10_gap": ("models/speech_pilot/kws10_c_qat/model_gap_s2.json", "speech_tune_stream_420k.npy", [256, 512, 1024, 2048]),
    "pu3_flat": ("models/paderborn/pu3_r1/model_flat_s1.json", "pu_tune_stream_flat.npy", [32, 64, 128, 256]),
    "pu3_gap": ("models/paderborn/pu3_r1/model_gap_s3.json", "pu_tune_stream_flat.npy", [32, 64, 128, 256]),
    # third domain (ADR-0028): the fault9 instances used in G4-G7, hop 128; stream from scripts/make_cwru_tune_stream.py
    "f9_flat": ("models/cwru_pilot/fault9_v1/model_flat_s1.json", "f9_tune_stream.npy", [128]),
    "f9_gap": ("models/cwru_pilot/fault9_v1/model_gap_s2.json", "f9_tune_stream.npy", [128]),
}
CONFIGS = ["B10", "B7", "B9", "B6", "B8"]


def git(*a):
    return subprocess.run(["git", *a], cwd=REPO, capture_output=True, text=True).stdout.strip()


def compiles(cfg, mpath, hop):
    tool = os.path.join(V2, "tools", "fv2c_b7.py" if cfg == "B7" else "fv2c.py")
    out = os.path.join(os.environ.get("TEMP", "."), "g10gate_compile")
    extra = ["--cert=1"] if cfg in ("B8", "B9") else []
    r = subprocess.run([PY, tool, os.path.join(V2, mpath), out, f"--hop={hop}"] + extra, capture_output=True, text=True)
    return r.returncode == 0, (r.stdout + r.stderr).strip().splitlines()[-1] if (r.stdout + r.stderr).strip() else ""


def main():
    out = sys.argv[1]
    opt = {a.split("=")[0][2:]: a.split("=", 1)[1] for a in sys.argv[2:] if "=" in a}
    nh = int(opt.get("hops", 200))
    only = opt["only"].split(",") if "only" in opt else CONFIGS
    mods = opt["models"].split(",") if "models" in opt else list(MODELS)
    os.makedirs(out, exist_ok=True)
    meta = os.path.join(out, "meta.json")
    if not os.path.exists(meta):
        json.dump(dict(what="G10 stage-2 exactness gate (ADR-0024 §4)", commit=git("rev-parse", "HEAD"),
                       dirty=git("status", "--porcelain", "--untracked-files=no").splitlines(),
                       command=" ".join(sys.argv), started_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                       evidence_class="SIM", hops=nh, epoch_at=nh // 2), open(meta, "w"), indent=1)
    summary = []
    for cfg in CONFIGS:
        if cfg not in only:
            continue
        for name, (mpath, stream, hops) in MODELS.items():
            if name not in mods:
                continue
            gap = json.load(open(os.path.join(V2, mpath)))["fc1"].get("input") == "frame_sum"
            for hop in hops:
                cell = f"{cfg}_{name}_{hop}"
                f = os.path.join(out, cell + ".json")
                if cfg in ("B8", "B9") and gap:
                    summary.append(dict(cell=cell, status="NOT_APPLICABLE", reason="certified head: flat heads only (ADR-0026)"))
                    continue
                ok, msg = compiles(cfg, mpath, hop)
                if not ok:
                    summary.append(dict(cell=cell, status="REJECTED_CAPACITY" if "capacity" in msg or "fit" in msg else "REJECTED", reason=msg))
                    continue
                if not os.path.exists(f):
                    t0 = time.time()
                    r = subprocess.run([PY, os.path.join(HERE, "run_g10.py"), cfg, os.path.join(V2, mpath), str(hop),
                                        os.path.join(DATA, stream), str(nh), f, f"--unit=gate", f"--epoch-at={nh // 2}"],
                                       capture_output=True, text=True)
                    if not os.path.exists(f):
                        log = (r.stdout + r.stderr)[-3000:]                 # FWRAM link overflow = capacity, not a fault
                        json.dump(dict(config=cfg, status="REJECTED_CAPACITY" if "region overflow" in log else "RUNNER_FAILED",
                                       log=log), open(f, "w"), indent=1)
                    rec = json.load(open(f)); rec["wall_s"] = round(time.time() - t0); json.dump(rec, open(f, "w"), indent=1)
                    print(cell, rec.get("status"), rec.get("hops_ok"), "/", rec.get("hops_checked"), rec["wall_s"], "s", flush=True)
                rec = json.load(open(f))
                summary.append(dict(cell=cell, status=rec.get("status"), hops_ok=rec.get("hops_ok"),
                                    hops_checked=rec.get("hops_checked"), epoch_at=rec.get("epoch_at")))
                json.dump(summary, open(os.path.join(out, "gate.json"), "w"), indent=1)
    json.dump(summary, open(os.path.join(out, "gate.json"), "w"), indent=1)
    bad = [s for s in summary if s["status"] not in ("OK", "NOT_APPLICABLE", "REJECTED_CAPACITY")]
    print("GATE", "PASS" if not bad else "FAIL", len(summary), "cells;", len(bad), "not ok")


if __name__ == "__main__":
    main()
