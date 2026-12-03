"""G1 freeze (ADR-0010/0011): record SHA256 of every frozen item BEFORE the test split is ever read.

Writes v2/models/manifests/freeze_g1.json. eval_test_once.py refuses to run unless every hash still matches.
"""
import datetime
import hashlib
import json
import os
import subprocess

V2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

FROZEN_MODELS = {
    "pu3_flat": "models/paderborn/pu3_r1/model_flat_s1.json",
    "pu3_gap": "models/paderborn/pu3_r1/model_gap_s3.json",
}
FROZEN_CODE = ["models/cwru_pilot/train.py", "models/paderborn/data.py", "scripts/pu_eval.py",
               "models/manifests/paderborn_pu3.json", "runtime/stream_sim.py",
               "reference/oracle.py", "runtime/c/fv2_ref.c", "runtime/c/fv2_ref.h", "spec/numeric_contract.md",
               ]


def sha(p):
    return hashlib.sha256(open(os.path.join(V2, p), "rb").read()).hexdigest()


def main():
    models = {}
    for k, p in FROZEN_MODELS.items():
        m = json.load(open(os.path.join(V2, p)))
        pt = os.path.splitext(p)[0] + "_fp32.pt"
        models[k] = dict(model=p, model_sha256=sha(p), fp32=pt, fp32_sha256=sha(pt),
                         exporter=m["training"].get("exporter"), arch=m["arch"].get("arch_preset"),
                         head=m["arch"]["head"], seed=m["training"]["seed"], qat_epochs=m["training"].get("qat_epochs"),
                         tune_fp32_acc=m["training"]["tune_fp32_acc"])
    out = dict(
        frozen_utc=datetime.datetime.now(datetime.UTC).isoformat(),
        git_head=subprocess.run(["git", "rev-parse", "HEAD"], cwd=V2, capture_output=True, text=True).stdout.strip(),
        adr=["ADR-0012", "ADR-0013"],
        secondary_workload=dict(dataset="Paderborn KAt pu3 (bearing split, ADR-0012)", sample_rate_hz=16000,
                                window_samples=1024, eval_hop_samples=512, hop_sweep=[32, 64, 128, 256],
                                accuracy_metrics=["window INT8 accuracy", "macro-F1", "confusion matrix",
                                                  "bearing-block bootstrap 95% CI (2000 draws, seed 20261203)"],
                                pre_freeze_round="gain augmentation x[0.5,2] + early stop on tune (one round)"),
        selection_rule="seed chosen on tune INT8 per-clip accuracy only; all seeds reported",
        models=models, code={p: sha(p) for p in FROZEN_CODE},
        note="tune estimate optimistic: early stop and seed choice both used tune; tune has one bearing per class")
    json.dump(out, open(os.path.join(V2, "models", "manifests", "freeze_g1_pu.json"), "w"), indent=1)
    print(json.dumps(out["models"], indent=1))


if __name__ == "__main__":
    main()
