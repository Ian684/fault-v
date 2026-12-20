"""Train a PTB-XL model with the frozen G1 trainer (models/cwru_pilot/train.py), without editing it.

The trainer's hash is recorded in the G1 freeze manifests, so it is loaded as a module and its `data` contract is
swapped for models/ptbxl/data.py. The run uses the trainer's default CWRU-style conv stack (window 1024 = 2.05 s at
500 Hz). Afterwards arch.dataset is set to "ptbxl" and model_sha256_of_body is recomputed the same way the trainer
computes it.
Usage (python -I): python -I v2/models/ptbxl/train.py --out <model.json> --classset ecg5 [trainer options]
"""
import hashlib
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main(argv):
    sys.path.insert(0, os.path.join(HERE, "..", "cwru_pilot"))  # the trainer imports its sibling data.py
    trainer = load("fv2_trainer", os.path.join(HERE, "..", "cwru_pilot", "train.py"))
    trainer.data = load("ptbxl_data", os.path.join(HERE, "data.py"))
    if "--dataset" in argv:
        sys.exit("--dataset is fixed to ptbxl by this wrapper")
    sys.argv = ["train.py", "--dataset", "cwru"] + argv  # 'cwru' keeps the swapped-in data module
    trainer.main()
    out = argv[argv.index("--out") + 1]
    with open(out) as f:
        model = json.load(f)
    model.pop("model_sha256_of_body")
    model["arch"]["dataset"] = "ptbxl"
    model["training"]["wrapper"] = "models/ptbxl/train.py"
    model["model_sha256_of_body"] = hashlib.sha256(json.dumps(model, sort_keys=True).encode()).hexdigest()
    with open(out, "w") as f:
        json.dump(model, f)
    print("relabelled", out, model["model_sha256_of_body"])


if __name__ == "__main__":
    main(sys.argv[1:])
