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
    "kws10_primary_flat": "models/speech_pilot/kws10_c/model_flat_s1.json",
    "kws10_gap": "models/speech_pilot/kws10_c_qat/model_gap_s2.json",
}
FROZEN_CODE = ["models/cwru_pilot/train.py", "models/speech_pilot/data.py", "runtime/stream_sim.py",
               "reference/oracle.py", "runtime/c/fv2_ref.c", "runtime/c/fv2_ref.h", "spec/numeric_contract.md",
               "scripts/eval_test_once.py", "models/manifests/speech_kws10.json"]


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
        adr=["ADR-0010", "ADR-0011", "ADR-0012"],
        primary_workload=dict(dataset="Speech Commands v0.02 kws10 (official speaker split; test = testing_list.txt)",
                              hop_samples=256, hop_ms=32, hop_sweep=[256, 512, 1024, 2048], sample_rate_hz=8000,
                              window_samples=8192, metric_primary="L2 latency per window at fixed clock (G2+)",
                              accuracy_metrics=["per-clip INT8 accuracy", "macro-F1", "confusion matrix",
                                                "speaker-block bootstrap 95% CI (2000 draws, seed 20261203)"]),
        selection_rule="seed chosen on tune INT8 per-clip accuracy only; all seeds reported",
        models=models, code={p: sha(p) for p in FROZEN_CODE},
        secondary="Paderborn (ADR-0012): frozen separately once its models exist; CWRU pilot-only")
    json.dump(out, open(os.path.join(V2, "models", "manifests", "freeze_g1.json"), "w"), indent=1)
    print(json.dumps(out["models"], indent=1))


if __name__ == "__main__":
    main()
