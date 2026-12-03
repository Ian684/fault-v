"""G0 pilot: exact streaming reuse + certified head on CWRU tune split, vs independent oracle.

Writes v2/evidence/runs/<run_id>/{result.json,windows.csv,meta.json}. Evidence class: SIM / THEORETICAL
(op counts and an op-weighted cost model; NOT cycles on hardware).
Usage: python g0_pilot.py --model ../models/cwru_pilot/model_int8.json [--oracle-every 1]
"""
import argparse
import csv
import datetime
import hashlib
import itertools
import json
import os
import platform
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
from stream_sim import CertifiedHead, Plan, StaleRead, StreamEngine  # noqa: E402

HEAD_GRID = dict(bound=["static", "meta"], test=["class", "pair"], order=["newest", "oldest", "weight"],
                 check_every=[1, 2, 4])


def sha(b):
    return hashlib.sha256(b).hexdigest()


def git(*a):
    try:
        return subprocess.check_output(["git", *a], cwd=V2, text=True).strip()
    except Exception as e:  # noqa: BLE001
        return f"ERR {e}"


def dense_conv_macs(model, plan):
    """MACs to recompute every conv output a window needs (B6), counted from the plan geometry."""
    c = model["convs"]
    n3 = plan.T
    n2 = (n3 - 1) * c[2]["s"] + c[2]["k"]
    n1 = (n2 - 1) * c[1]["s"] + c[1]["k"]
    return sum(n * np.array(cv["weight"]).size for n, cv in zip([n1, n2, n3], c))


def windows_of(n_samples, W, hop, first_end):
    t = first_end
    while t < n_samples:
        yield t
        t += hop


def run_stream(model, oracle, x, hop, oracle_every, rng, heads, label, group, rows, mism, rf, int4=None):
    W = model["arch"]["window"]
    eng = StreamEngine(model, hop)
    eng.push(x)
    plan = eng.plan
    first_end = W - 1
    full_head = CertifiedHead(model)
    wi = 0
    for t_end in windows_of(len(x), W, hop, first_end):
        before = eng.macs
        frames, fmax = eng.frames_for_window(t_end)
        new_macs = eng.macs - before
        cold = (t_end - W + 1) < rf
        cls_full, z_full, h_full = full_head.full(frames)
        row = dict(group=group, label=label, t_end=t_end, hop=hop, cold=int(cold), reuse_conv_macs=new_macs,
                   cls_int8=cls_full)
        if oracle_every and wi % oracle_every == 0:
            o = oracle.window(x, t_end)
            same = (np.array_equal(o["frames"], frames) and list(map(int, h_full)) == o["hidden"]
                    and list(map(int, z_full)) == o["logits"] and o["cls"] == cls_full)
            row["oracle_checked"] = 1
            row["oracle_exact"] = int(same)
            if not same:
                mism.append(dict(kind="stream_vs_oracle", group=group, t_end=t_end))
        for name, hd in heads.items():
            r = hd.run(frames, fmax)
            row[f"{name}|macs"] = r["macs"]
            row[f"{name}|ops"] = r["bound_ops"]
            row[f"{name}|cert"] = int(r["certified"])
            if r["cls"] != cls_full:
                mism.append(dict(kind="head_vs_full", head=name, group=group, t_end=t_end))
        if int4 is not None:
            r = int4.run(frames)
            row["int4|cert"] = int(r["certified"])
            row["int4|macs4"] = r["macs4"]
            row["int4|macs8"] = r["macs8"]
            if r["cls"] != cls_full:
                mism.append(dict(kind="int4_vs_full", group=group, t_end=t_end))
        rows.append(row)
        wi += 1
    return plan


class Int4Head:
    """H-P pilot: FC1 with INT4-rounded weights + rigorous error bound, INT8 fallback when not certified."""

    def __init__(self, model, test_head):
        self.h = test_head
        W1 = self.h.W1
        q = np.clip(np.round(W1 / 16.0), -8, 7).astype(np.int64)
        self.W1a = q * 16
        self.E = np.abs(W1 - self.W1a)  # exact per-weight error magnitude (offline)
        C = self.h.C
        self.Emax_f = self.E.reshape(self.h.H, self.h.T, C).max(axis=2)  # (H,T)

    def run(self, frames):
        h = self.h
        feat = frames.T.reshape(-1)
        acc_a = h.B1 + self.W1a @ feat  # INT4 MACs
        sumx = frames.sum(axis=0)  # per-frame sum (metadata, x>=0)
        err = (self.Emax_f * sumx[None, :]).sum(axis=1)  # |acc - acc_a| <= err (sound since x>=0)
        from stream_sim import relu_rq
        hl = relu_rq(acc_a - err, h.M1, h.S1)
        hu = relu_rq(acc_a + err, h.M1, h.S1)
        k, _ = h._certify(hl, hu)
        if k is not None:
            return dict(cls=k, certified=True, macs4=h.H * h.T * h.C, macs8=0)
        cls, _, _ = h.full(frames)
        return dict(cls=cls, certified=False, macs4=h.H * h.T * h.C, macs8=h.H * h.T * h.C + h.K * h.H)


PRIMARY_HEAD = "hm-meta-w2-incr"


class HMHead:
    def __init__(self, model, ub, order, incremental):
        self.h = CertifiedHead(model)
        self.a = (ub, order, incremental)

    def run(self, frames, fmax):
        ub, order, inc = self.a
        return self.h.run_hm(frames, fmax, ub=ub, order=order, incremental=inc)


def edge_case_streams(rng, W):
    n = W * 3
    yield "zeros", np.zeros(n, dtype=np.int64)
    yield "all_pos_max", np.full(n, 127, dtype=np.int64)
    yield "all_neg_min", np.full(n, -128, dtype=np.int64)
    yield "alternating_extreme", np.where(np.arange(n) % 2 == 0, 127, -128).astype(np.int64)
    imp = np.zeros(n, dtype=np.int64)
    imp[::97] = 127
    yield "impulses", imp
    for s in range(3):
        yield f"uniform_noise_{s}", rng.integers(-128, 128, n).astype(np.int64)
    sq = np.where((np.arange(n) // 37) % 2 == 0, 127, -128).astype(np.int64)
    yield "square_37", sq


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--oracle-every", type=int, default=1)
    ap.add_argument("--hops", default="128,64,256,512")
    ap.add_argument("--seed", type=int, default=20261203)
    a = ap.parse_args()
    t0 = time.time()
    run_id = datetime.datetime.now(datetime.UTC).replace(tzinfo=None).strftime("%Y%m%dT%H%M%SZ") + "_" + uuid.uuid4().hex[:8]
    out = os.path.join(V2, "evidence", "runs", "g0_pilot_" + run_id)
    os.makedirs(out)
    raw = open(a.model, "rb").read()
    model = json.loads(raw)
    oracle = Oracle(model)
    rng = np.random.default_rng(a.seed)
    heads = {}
    for b, t, o, ce in itertools.product(*HEAD_GRID.values()):
        heads[f"{b}-{t}-{o}-c{ce}"] = CertifiedHead(model, bound=b, test=t, order=o, check_every=ce)
    for ub, od, inc in itertools.product(["static", "meta", "sum"], ["index", "w2"], [False, True]):
        heads[f"hm-{ub}-{od}-{'incr' if inc else 'naive'}"] = HMHead(model, ub, od, inc)
    int4 = Int4Head(model, CertifiedHead(model, bound="meta", test="pair"))
    rf = 68
    tune = data.recordings("tune")
    scale = model["input_scale"]
    rows, mism, edge_rows = [], [], []
    hops = [int(h) for h in a.hops.split(",")]
    for hi_, hop in enumerate(hops):
        oe = a.oracle_every if hi_ == 0 else max(a.oracle_every, 8)
        for r in tune:
            x = data.quantize_signal(r["signal"], scale)
            run_stream(model, oracle, x, hop, oe, rng, heads if hop == hops[0] else
                       {k: v for k, v in heads.items() if k in (PRIMARY_HEAD, "meta-pair-newest-c1")},
                       r["label"], r["group"], rows, mism, rf, int4 if hop == hops[0] else None)
        print(f"hop {hop}: windows so far {len(rows)} mismatches {len(mism)} t={time.time()-t0:.0f}s", flush=True)
    # directed edge cases (every window oracle-checked) incl. reset/gap
    for name, x in edge_case_streams(rng, model["arch"]["window"]):
        er = []
        run_stream(model, oracle, x, hops[0], 1, rng, heads, -1, "edge/" + name, er, mism, rf, int4)
        edge_rows += er
    # reset / gap: state invalidated, new epoch must equal oracle on the post-gap stream
    eng = StreamEngine(model, hops[0])
    xa = data.quantize_signal(tune[1]["signal"][:5000], scale)
    xb = data.quantize_signal(tune[2]["signal"][:5000], scale)
    eng.push(xa)
    eng.frames_for_window(4095)
    eng.reset()
    eng.push(xb)
    gap_ok = True
    for t_end in range(1023, 5000, hops[0]):
        fr, _ = eng.frames_for_window(t_end)
        if not np.array_equal(fr, oracle.window(xb, t_end)["frames"]):
            gap_ok = False
    # stale-read negative control: shrink the ring and require StaleRead
    stale_detected = False
    eng2 = StreamEngine(model, hops[0])
    eng2.rings[1].cap = 3
    eng2.rings[1].buf = eng2.rings[1].buf[:, :3]
    eng2.rings[1].tag = eng2.rings[1].tag[:3]
    eng2.rings[1].epoch = eng2.rings[1].epoch[:3]
    eng2.rings[1].meta_max = eng2.rings[1].meta_max[:3]
    eng2.push(xa)
    try:
        eng2.frames_for_window(2047)
    except StaleRead:
        stale_detected = True
    # unsupported phase must be rejected
    phase_rejected = False
    try:
        Plan(model, 100)
    except ValueError:
        phase_rejected = True
    # B6 dense recompute cross-check on a few windows
    b6_ok = True
    eng3 = StreamEngine(model, hops[0])
    eng3.push(xa)
    for t_end in [1023, 2047, 4095]:
        before = eng3.macs
        fr, _ = eng3.frames_for_window(t_end, recompute=True)
        b6_measured = eng3.macs - before
        if not np.array_equal(fr, oracle.window(xa, t_end)["frames"]):
            b6_ok = False
    with open(os.path.join(out, "windows.csv"), "w", newline="") as f:
        keys = sorted({k for r in rows for k in r})
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    with open(os.path.join(out, "edge_windows.csv"), "w", newline="") as f:
        keys = sorted({k for r in edge_rows for k in r})
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(edge_rows)
    res = summarize(model, rows, edge_rows, hops, mism)
    res.update(gap_reset_exact=gap_ok, stale_read_negative_control_detected=stale_detected,
               unaligned_hop_rejected=phase_rejected, b6_recompute_exact=b6_ok, b6_measured_macs_last=b6_measured)
    meta = dict(run_id=run_id, utc=datetime.datetime.now(datetime.UTC).replace(tzinfo=None).isoformat() + "Z", command=" ".join(sys.argv),
                git_head=git("rev-parse", "HEAD"), git_dirty=git("status", "--porcelain"),
                model_file_sha256=sha(raw), python=sys.version, numpy=np.__version__, platform=platform.platform(),
                seed=a.seed, wall_s=round(time.time() - t0, 1), evidence_class="SIM+THEORETICAL",
                data_files={str(r["file_id"]): data.sha256(os.path.join(data.DATA_DIR, f"{r['file_id']}.mat"))
                            for r in tune},
                scripts={p: sha(open(os.path.join(V2, p), "rb").read()) for p in
                         ["scripts/g0_pilot.py", "runtime/stream_sim.py", "reference/oracle.py",
                          "models/cwru_pilot/data.py"]})
    json.dump(meta, open(os.path.join(out, "meta.json"), "w"), indent=1)
    json.dump(res, open(os.path.join(out, "result.json"), "w"), indent=1)
    print(json.dumps(res["headline"], indent=1))
    print("evidence:", out)


def summarize(model, rows, edge_rows, hops, mism):
    W1 = np.array(model["fc1"]["weight"])
    head_full_macs = W1.size + np.array(model["fc2"]["weight"]).size
    res = dict(mismatches=mism[:50], mismatch_count=len(mism))
    per_hop = {}
    for hop in hops:
        R = [r for r in rows if r["hop"] == hop]
        warm = [r for r in R if not r["cold"]]
        plan = Plan(model, hop)
        dense = dense_conv_macs(model, plan)
        reuse = float(np.median([r["reuse_conv_macs"] for r in warm[1:]]))  # first window computes from scratch
        b6 = dense + head_full_macs
        b7 = reuse + head_full_macs
        d = dict(windows=len(R), warm=len(warm), oracle_checked=sum(r.get("oracle_checked", 0) for r in R),
                 oracle_exact=sum(r.get("oracle_exact", 0) for r in R), dense_conv_macs=int(dense),
                 reuse_conv_macs_median=reuse, head_full_macs=int(head_full_macs),
                 b6_work=b6, b7_work=b7, head_share_of_b7=head_full_macs / b7,
                 amdahl_max_b9_over_b7=b7 / reuse, state_bytes=plan.state_bytes(), ring_caps=plan.caps)
        heads = sorted({k.split("|")[0] for r in R for k in r if k.endswith("|macs")})
        hres = {}
        for h in heads:
            hm = np.array([r[f"{h}|macs"] for r in warm], dtype=float)
            ho = np.array([r[f"{h}|ops"] for r in warm], dtype=float)
            hc = np.array([r[f"{h}|cert"] for r in warm], dtype=float)
            for wop in (1.0, 2.0):
                work_b9 = reuse + hm + wop * ho
                work_b8 = dense + hm + wop * ho
                hres.setdefault(h, {})[f"opw{wop:g}"] = dict(
                    cert_rate=hc.mean(), head_macs_mean=hm.mean(), bound_ops_mean=ho.mean(),
                    b9_work_mean=work_b9.mean(), b9_work_p95=float(np.percentile(work_b9, 95)),
                    b9_work_max=work_b9.max(), speedup_b9_vs_b7_mean_work=b7 / work_b9.mean(),
                    speedup_b9_vs_b6_mean_work=b6 / work_b9.mean(), speedup_b8_vs_b6=b6 / work_b8.mean(),
                    worst_case_b9_over_b7=work_b9.max() / b7)
        d["heads"] = hres
        if any("int4|cert" in r for r in warm):
            c4 = np.array([r["int4|cert"] for r in warm], dtype=float)
            m4 = np.array([r["int4|macs4"] for r in warm], dtype=float)
            m8 = np.array([r["int4|macs8"] for r in warm], dtype=float)
            d["int4_pilot"] = {f"int4_cost_{w4}": dict(cert_rate=c4.mean(),
                                                         head_work_mean=float((w4 * m4 + m8).mean()),
                                                         vs_int8_full_head=float((w4 * m4 + m8).mean() / head_full_macs))
                               for w4 in (0.5, 1.0)}
        per_class = {}
        for lab in sorted({r["label"] for r in warm}):
            Rl = [r for r in warm if r["label"] == lab]
            per_class[lab] = dict(n=len(Rl), int8_acc=float(np.mean([r["cls_int8"] == lab for r in Rl])),
                                  cert_rate_primary=float(np.mean([r[f"{PRIMARY_HEAD}|cert"] for r in Rl])))
        d["per_class"] = per_class
        d["int8_tune_accuracy_warm"] = float(np.mean([r["cls_int8"] == r["label"] for r in warm]))
        per_hop[hop] = d
    res["per_hop"] = per_hop
    E = edge_rows
    res["edge"] = dict(windows=len(E), oracle_exact=sum(r.get("oracle_exact", 0) for r in E),
                       cert_rate_primary=float(np.mean([r[f"{PRIMARY_HEAD}|cert"] for r in E])),
                       cert_rate_frame_major_meta_pair_newest_c1=float(np.mean([r["meta-pair-newest-c1|cert"] for r in E])))
    p = per_hop[hops[0]]
    best = max(p["heads"].items(), key=lambda kv: kv[1]["opw1"]["speedup_b9_vs_b7_mean_work"])
    res["headline"] = dict(primary_hop=hops[0], windows=p["windows"], oracle_checked=p["oracle_checked"],
                           oracle_exact=p["oracle_exact"], mismatch_count=len(mism),
                           int8_tune_acc=p["int8_tune_accuracy_warm"], head_share_of_b7=p["head_share_of_b7"],
                           amdahl_max_b9_over_b7=p["amdahl_max_b9_over_b7"],
                           b7_over_b6=p["b6_work"] / p["b7_work"], best_head=best[0], best_head_opw1=best[1]["opw1"],
                           best_head_opw2=best[1]["opw2"], primary_head=PRIMARY_HEAD,
                           primary_head_per_hop={h: per_hop[h]["heads"][PRIMARY_HEAD] for h in hops},
                           b7_over_b6_per_hop={h: per_hop[h]["b6_work"] / per_hop[h]["b7_work"] for h in hops},
                           edge=res["edge"])
    return res


if __name__ == "__main__":
    main()
