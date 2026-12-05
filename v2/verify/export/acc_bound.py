"""E08 overflow: worst-case accumulator magnitude of every frozen model vs the INT32 accumulator.

Bound per output: |bias| + sum(|w|) * max|input| (input int8 -> 128; post-ReLU activations 0..127; fc2 input 0..127).
GAP heads sum T frames before fc1 (input bound T*127). Pure static bound over the frozen weights: no data used.
Usage: python acc_bound.py <out.json>
"""
import json, os, sys
import numpy as np
V2 = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import glob
res, todo = {}, []
for fz in ("freeze_g1.json", "freeze_g1_pu.json"):
    for name, rec in json.load(open(os.path.join(V2, "models", "manifests", fz)))["models"].items():
        todo.append((name, rec["model"]))
for p in sorted(glob.glob(os.path.join(V2, "models", "cwru_pilot", "fault9_v1", "*.json"))):  # CWRU fault9 (SoC/board workload)
    todo.append(("fault9_v1/" + os.path.basename(p)[:-5], os.path.relpath(p, V2).replace(os.sep, "/")))
for name, path in todo:
        m = json.load(open(os.path.join(V2, path)))
        rows, xin = [], 128
        T = m["arch"]["window"]
        for i, c in enumerate(m["convs"]):
            W = np.abs(np.array(c["weight"], dtype=np.int64)).reshape(len(c["bias"]), -1).sum(1)
            b = np.abs(np.array(c["bias"], dtype=np.int64))
            rows.append((f"conv{i}", int((b + W * xin).max()))); xin = 127; T //= c["s"]
        f1 = m["fc1"]; gap = m["arch"].get("head") == "gap"
        W1 = np.abs(np.array(f1["weight"], dtype=np.int64)); W1 = W1.reshape(W1.shape[0], -1).sum(1)
        rows.append(("fc1", int((np.abs(np.array(f1["bias"], dtype=np.int64)) + W1 * (127 * T if gap else 127)).max())))
        W2 = np.abs(np.array(m["fc2"]["weight"], dtype=np.int64)).sum(1)
        rows.append(("fc2", int((np.abs(np.array(m["fc2"]["bias"], dtype=np.int64)) + W2 * 127).max())))
        mx = max(v for _, v in rows)
        res[name] = dict(path=path, gap=bool(gap), layers=dict(rows), max_abs_acc=mx,
                         headroom_bits=round(float(np.log2((2 ** 31 - 1) / mx)), 2), fits_int32=mx < 2 ** 31)
ok = all(r["fits_int32"] for r in res.values())
json.dump(dict(verdict="PASS" if ok else "FAIL", models=res), open(sys.argv[1], "w"), indent=1)
for k, r in res.items(): print(k, r["max_abs_acc"], r["headroom_bits"], r["fits_int32"])
print("PASS" if ok else "FAIL"); sys.exit(0 if ok else 1)
