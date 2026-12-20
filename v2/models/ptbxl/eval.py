"""PTB-XL evaluation (G10b, ADR-0037): FP32 and INT8 window accuracy, macro-F1, patient-bootstrap CI.
Reuses evaluate() of scripts/pu_eval.py unchanged (INT8 path = runtime stream engine, hop 512, + integer head;
FP32 = torch on the same quantized windows; the first cold window of each record is skipped).

  python -I eval.py tune model.json [...]   # model selection, tune fold only
  python -I eval.py test                    # after the G10b stage-2 freeze only, ONCE (not implemented yet)
"""
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(os.path.dirname(HERE))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    mode = sys.argv[1]
    if mode != "tune":
        sys.exit("only 'tune' exists; the test evaluation is added with the G10b stage-2 freeze")
    pu_eval = load("pu_eval", os.path.join(V2, "scripts", "pu_eval.py"))  # also puts runtime/ and the trainer on sys.path
    ecg = load("ptbxl_data", os.path.join(HERE, "data.py"))
    recs = ecg.recordings("tune", "ecg5")
    for p in sys.argv[2:]:
        r = pu_eval.evaluate(p, recs, ecg)
        print(json.dumps({k: r[k] for k in ["model", "windows", "fp32_acc", "int8_acc", "int8_minus_fp32_pp",
                                             "int8_macro_f1", "confusion_matrix"]}), flush=True)


if __name__ == "__main__":
    main()
