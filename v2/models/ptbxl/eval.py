"""PTB-XL evaluation (G10b, ADR-0037): FP32 and INT8 window accuracy, macro-F1, patient-bootstrap CI.
Reuses evaluate() of scripts/pu_eval.py unchanged (INT8 path = runtime stream engine, hop 512, + integer head;
FP32 = torch on the same quantized windows; the first cold window of each record is skipped).

  python -I eval.py tune model.json [...]   # model selection, tune fold only
  FAULTV2_UNSEAL_TEST=1 python -I eval.py test   # after the G10b stage-2 freeze only, ONCE: both registered models
                                                 # on fold 10, 95% CI by patient bootstrap (2000 draws, seed 20261203)
"""
import datetime
import hashlib
import importlib.util
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(os.path.dirname(HERE))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


KEYS = ["model", "windows", "fp32_acc", "int8_acc", "int8_minus_fp32_pp", "int8_macro_f1", "confusion_matrix"]


def test_once(pu_eval, ecg):
    import numpy as np
    reg_path = os.path.join(V2, "benchmarks", "g10b", "registry.json")
    reg = json.load(open(reg_path))
    if reg.get("frozen") is not True:
        sys.exit("registry.json is not frozen: fold 10 stays sealed")
    if os.environ.get("FAULTV2_UNSEAL_TEST") != "1":
        sys.exit("set FAULTV2_UNSEAL_TEST=1 to open fold 10")
    git = lambda *a: subprocess.run(["git", "-C", V2, *a], capture_output=True, text=True, check=True).stdout.strip()
    if git("status", "--porcelain", "--untracked-files=no"):
        sys.exit("tracked files are modified: commit first")
    commit = git("rev-parse", "HEAD")
    root = os.path.join(V2, "evidence", "runs")
    done = [d for d in os.listdir(root) if d.startswith("g10b_test_accuracy_")]
    if done:
        sys.exit(f"the fold-10 evaluation already ran once: {done}")
    recs = ecg.recordings("test", "ecg5")
    out = dict(evidence_class="SIM", adr="ADR-0037", split="fold 10 (test), ecg5, lead II", records=len(recs),
               patients=len({r["group"] for r in recs}), models={})
    for name, rel in reg["models"].items():
        r = pu_eval.evaluate(os.path.join(V2, rel), recs, ecg, rng=np.random.default_rng(20261203))
        out["models"][name] = dict({k: r[k] for k in KEYS},
                                   int8_acc_ci95_patient_bootstrap=r["int8_acc_ci95_bearing_bootstrap"],
                                   bootstrap=dict(r["bootstrap"], unit="patient"),
                                   primary=(name == reg["primary"]["model"]))
        print(json.dumps(out["models"][name]), flush=True)
    utc = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    d = os.path.join(root, f"g10b_test_accuracy_{utc}_{commit[:7]}")
    os.makedirs(d)
    json.dump(out, open(os.path.join(d, "accuracy.json"), "w"), indent=2)
    sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
    meta = dict(commit=commit, dirty=False, command="FAULTV2_UNSEAL_TEST=1 python -I v2/models/ptbxl/eval.py test",
                utc=utc, registry_sha256=sha(reg_path),
                models_sha256={n: sha(os.path.join(V2, p)) for n, p in reg["models"].items()},
                accuracy_sha256=sha(os.path.join(d, "accuracy.json")))
    json.dump(meta, open(os.path.join(d, "meta.json"), "w"), indent=2)
    print(d)


def main():
    mode = sys.argv[1]
    if mode not in ("tune", "test"):
        sys.exit("mode is 'tune' or 'test'")
    pu_eval = load("pu_eval", os.path.join(V2, "scripts", "pu_eval.py"))  # also puts runtime/ and the trainer on sys.path
    ecg = load("ptbxl_data", os.path.join(HERE, "data.py"))
    if mode == "test":
        return test_once(pu_eval, ecg)
    recs = ecg.recordings("tune", "ecg5")
    for p in sys.argv[2:]:
        r = pu_eval.evaluate(p, recs, ecg)
        print(json.dumps({k: r[k] for k in KEYS}), flush=True)


if __name__ == "__main__":
    main()
