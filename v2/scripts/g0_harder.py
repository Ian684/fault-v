"""G0 harder-data pilot (direction (a), 2026-12-03): CWRU fault9 cross-load, flat vs GAP head, 3 seeds.

For every model: INT8 tune accuracy (oracle-checked sample), certified-head stats for flat heads, and the op-count
cost of B6/B7/B9 (flat) and B7-GAP (rolling frame sum, fully reusable head). Evidence class SIM + op-count estimate.
Usage: python g0_harder.py --models ../models/cwru_pilot/fault9/model_*.json --hop 128
"""
import argparse
import datetime
import glob
import hashlib
import json
import os
import subprocess
import sys
import time
import uuid

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(V2, "reference"))
sys.path.insert(0, os.path.join(V2, "runtime"))
sys.path.insert(0, os.path.join(V2, "models", "cwru_pilot"))
import data  # noqa: E402
from oracle import Oracle  # noqa: E402
from stream_sim import CertifiedHead, StreamEngine, relu_rq  # noqa: E402

def receptive_field(model):
    rf, mult = 1, 1
    for c in model["convs"]:
        rf += (c["k"] - 1) * mult
        mult *= c["s"]
    return rf


def load_speech_data():
    import importlib.util
    spec = importlib.util.spec_from_file_location("speech_data", os.path.join(V2, "models", "speech_pilot", "data.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def gap_head(model, frames):
    f1, f2 = model["fc1"], model["fc2"]
    W1 = np.array(f1["weight"], dtype=np.int64)
    feat = frames.sum(axis=1)
    h = relu_rq(np.array(f1["bias"], dtype=np.int64) + W1 @ feat, f1["M"], f1["shift"])
    z = np.array(f2["bias"], dtype=np.int64) + np.array(f2["weight"], dtype=np.int64) @ h
    return int(np.argmax(z)), z, h


def dense_conv_macs(model, T):
    c = model["convs"]
    n3 = T
    n2 = (n3 - 1) * c[2]["s"] + c[2]["k"]
    n1 = (n2 - 1) * c[1]["s"] + c[1]["k"]
    return sum(n * np.array(cv["weight"]).size for n, cv in zip([n1, n2, n3], c))


def evaluate(path, hop, oracle_every, classset, max_speakers=None):
    raw = open(path, "rb").read()
    model = json.loads(raw)
    gap = model["fc1"].get("input") == "frame_sum"
    oracle = Oracle(model)
    W = model["arch"]["window"]
    T = oracle.T
    hd = None if gap else CertifiedHead(model)
    RF = receptive_field(model)
    speech = model["arch"].get("dataset") == "speech"
    if speech:
        sd = load_speech_data()
        recs = sd.streams("tune", max_speakers=max_speakers)
        quant = sd.quantize_signal
    else:
        recs = data.recordings("tune", classset)
        quant = data.quantize_signal
    rows = []
    mism = 0
    o_checked = o_exact = 0
    for r in recs:
        x = quant(r["signal"], model["input_scale"])
        eng = StreamEngine(model, hop)
        eng.push(x)
        for wi, t_end in enumerate(range(W - 1, len(x), hop)):
            before = eng.macs
            frames, fmax = eng.frames_for_window(t_end)
            new_macs = eng.macs - before
            if gap:
                cls, z, h = gap_head(model, frames)
            else:
                cls, z, h = hd.full(frames)
            if speech:  # label = clip slot holding the window centre; 'aligned' = window equals one slot
                slot = (t_end - W // 2) // W
                label = r["slot_labels"][min(slot, len(r["slot_labels"]) - 1)]
                aligned = (t_end + 1) % W == 0
            else:
                label, aligned = r["label"], True
            row = dict(label=label, cls=cls, cold=(t_end - W + 1) < RF, new_macs=new_macs, aligned=aligned)
            if oracle_every and wi % oracle_every == 0:
                o = oracle.window(x, t_end)
                o_checked += 1
                same = (np.array_equal(o["frames"], frames) and list(map(int, h)) == o["hidden"]
                        and list(map(int, z)) == o["logits"] and o["cls"] == cls)
                o_exact += int(same)
            if not gap:
                rr = hd.run_hm(frames, fmax, ub="meta", order="w2", incremental=True)
                row.update(cert=rr["certified"], hmacs=rr["macs"], hops=rr["bound_ops"])
                mism += int(rr["cls"] != cls)
                rc = hd.run_hm_class(frames, fmax)
                row.update(cert_c=rc["certified"], hmacs_c=rc["macs"], hops_c=rc["bound_ops"])
                mism += int(rc["cls"] != cls)
            rows.append(row)
    warm = [r for r in rows if not r["cold"]]
    acc = float(np.mean([r["cls"] == r["label"] for r in warm]))
    acc_aligned = float(np.mean([r["cls"] == r["label"] for r in warm if r["aligned"]]))
    per_class = {}
    for lab in sorted({r["label"] for r in warm}):
        Rl = [r for r in warm if r["label"] == lab]
        per_class[lab] = float(np.mean([r["cls"] == lab for r in Rl]))
    macro = float(np.mean(list(per_class.values())))
    reuse = float(np.median([r["new_macs"] for r in warm[1:]]))
    C = model["convs"][-1]["cout"]
    W1 = np.array(model["fc1"]["weight"])
    W2 = np.array(model["fc2"]["weight"])
    head = W1.size + W2.size
    res = dict(model=os.path.basename(path), model_sha256=hashlib.sha256(raw).hexdigest(), head="gap" if gap else "flat",
               seed=model["training"]["seed"], tune_fp32_acc_last_epoch=model["training"]["tune_fp32_acc"],
               windows=len(rows), warm=len(warm), int8_tune_acc=acc, int8_tune_acc_aligned=acc_aligned,
               receptive_field=RF, streams=len(recs), int8_tune_macro_recall=macro,
               per_class_recall=per_class, oracle_checked=o_checked, oracle_exact=o_exact,
               reuse_conv_macs=reuse, dense_conv_macs=int(dense_conv_macs(model, T)), head_macs=int(head))
    if gap:
        new_frames = hop // oracle.total_stride
        roll = 2 * C * new_frames  # add new frame, subtract evicted frame (exact int32 rolling sum)
        res["b7_gap_work"] = reuse + roll + head
        res["b6_gap_work"] = res["dense_conv_macs"] + C * T + head
    else:
        cert = np.array([r["cert"] for r in warm], dtype=float)
        hm = np.array([r["hmacs"] for r in warm], dtype=float)
        ho = np.array([r["hops"] for r in warm], dtype=float)
        b7 = reuse + head
        res.update(cert_rate=float(cert.mean()), cert_mismatches=mism, head_macs_mean=float(hm.mean()),
                   bound_ops_mean=float(ho.mean()), b6_work=res["dense_conv_macs"] + head, b7_work=b7,
                   b9_over_b7_opw1=b7 / float((reuse + hm + ho).mean()),
                   b9_over_b7_opw2=b7 / float((reuse + hm + 2 * ho).mean()),
                   b9_worst_over_b7_opw1=float((reuse + hm + ho).max()) / b7,
                   head_share_b7=head / b7)
        cc = np.array([r["cert_c"] for r in warm], dtype=float)
        hmc = np.array([r["hmacs_c"] for r in warm], dtype=float)
        hoc = np.array([r["hops_c"] for r in warm], dtype=float)
        res.update(class_cert_rate=float(cc.mean()), class_head_macs_mean=float(hmc.mean()),
                   class_bound_ops_mean=float(hoc.mean()),
                   class_b9_over_b7_opw1=b7 / float((reuse + hmc + hoc).mean()),
                   class_b9_over_b7_opw2=b7 / float((reuse + hmc + 2 * hoc).mean()),
                   ideal_free_bound_b9_over_b7=b7 / float((reuse + np.minimum(hm, hmc)).mean()))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", required=True)
    ap.add_argument("--hop", type=int, default=128)
    ap.add_argument("--oracle-every", type=int, default=20)
    ap.add_argument("--classset", default="fault9")
    ap.add_argument("--max-speakers", type=int, default=None)
    a = ap.parse_args()
    paths = sorted(p for g in a.models for p in glob.glob(g))
    t0 = time.time()
    run_id = datetime.datetime.now(datetime.UTC).strftime("%Y%m%dT%H%M%SZ") + "_" + uuid.uuid4().hex[:8]
    out = os.path.join(V2, "evidence", "runs", "g0_harder_" + run_id)
    os.makedirs(out)
    results = []
    for p in paths:
        r = evaluate(p, a.hop, a.oracle_every, a.classset, a.max_speakers)
        results.append(r)
        print(json.dumps({k: v for k, v in r.items() if k not in ("per_class_recall",)}), flush=True)
    by = {}
    for r in results:
        by.setdefault(r["head"], []).append(r)
    summary = {h: dict(n=len(v), int8_acc_mean=float(np.mean([r["int8_tune_acc"] for r in v])),
                       int8_acc_min=float(np.min([r["int8_tune_acc"] for r in v])),
                       int8_acc_max=float(np.max([r["int8_tune_acc"] for r in v])),
                       macro_recall_mean=float(np.mean([r["int8_tune_macro_recall"] for r in v])))
               for h, v in by.items()}
    if "flat" in by:
        f = by["flat"]
        summary["flat"].update(cert_rate_mean=float(np.mean([r["cert_rate"] for r in f])),
                               b9_over_b7_opw1_mean=float(np.mean([r["b9_over_b7_opw1"] for r in f])),
                               b9_over_b7_opw2_mean=float(np.mean([r["b9_over_b7_opw2"] for r in f])),
                               b7_work=f[0]["b7_work"], cert_mismatches=sum(r["cert_mismatches"] for r in f),
                               b9_work_opw1_mean=float(np.mean([r["b7_work"] / r["b9_over_b7_opw1"] for r in f])))
    if "gap" in by:
        summary["gap"].update(b7_gap_work=by["gap"][0]["b7_gap_work"], b6_gap_work=by["gap"][0]["b6_gap_work"])
    if "flat" in by and "gap" in by:
        summary["gap_b7_vs_flat_b9_opw1"] = summary["flat"]["b9_work_opw1_mean"] / summary["gap"]["b7_gap_work"]
        summary["gap_b7_vs_flat_b7"] = summary["flat"]["b7_work"] / summary["gap"]["b7_gap_work"]
    meta = dict(run_id=run_id, command=" ".join(sys.argv), hop=a.hop, classset=a.classset,
                git_head=subprocess.run(["git", "rev-parse", "HEAD"], cwd=V2, capture_output=True, text=True).stdout.strip(),
                git_dirty=subprocess.run(["git", "status", "--porcelain"], cwd=V2, capture_output=True, text=True).stdout,
                scripts={p: hashlib.sha256(open(os.path.join(V2, p), "rb").read()).hexdigest() for p in
                         ["scripts/g0_harder.py", "runtime/stream_sim.py", "reference/oracle.py",
                          "models/cwru_pilot/data.py", "models/cwru_pilot/train.py"]},
                wall_s=round(time.time() - t0, 1), evidence_class="SIM+op-count estimate")
    json.dump(dict(results=results, summary=summary), open(os.path.join(out, "result.json"), "w"), indent=1)
    json.dump(meta, open(os.path.join(out, "meta.json"), "w"), indent=1)
    print(json.dumps(summary, indent=1))
    print("evidence:", out)


if __name__ == "__main__":
    main()
