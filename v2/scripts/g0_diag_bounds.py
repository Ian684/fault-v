"""G0 bound diagnostics (iteration 1): why input-frame-major bounds never certify, and the hidden-major variant.

Hidden-major (HM): compute hidden units fully one at a time (offline order); unprocessed hidden units are
bounded by h_j in [0, U_j] with U_j = relu_rq(B1_j + sum_f xmax_f * Pos_jf) (meta) or 127 (static).
Certify candidate k when every pairwise lower margin over the box is > 0.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(V2, "runtime"))
sys.path.insert(0, os.path.join(V2, "models", "cwru_pilot"))
import data  # noqa: E402
from stream_sim import CertifiedHead, StreamEngine, relu_rq  # noqa: E402


def hm_run(hd, frames, fmax, order, ub_mode):
    feat = frames.T.reshape(-1)
    H, K = hd.H, hd.K
    ops = 0
    if ub_mode == "meta":
        U = relu_rq(hd.B1 + (hd.Pos * fmax[None, :]).sum(axis=1), hd.M1, hd.S1)
        ops += hd.H * hd.T
    elif ub_mode == "sum":  # x>=0: sum_c w x <= wmax_jf * sum_c x  (per-frame sums as metadata)
        s = frames.sum(axis=0)
        wmax = hd.W1f.max(axis=2)
        U = relu_rq(hd.B1 + (np.maximum(wmax, 0) * s[None, :]).sum(axis=1), hd.M1, hd.S1)
        ops += hd.H * hd.T
    else:
        U = np.full(H, 127, dtype=np.int64)
    lo = np.zeros(H, dtype=np.int64)
    hi = U.copy()
    macs = 0
    for step, j in enumerate(order, 1):
        h = relu_rq(hd.B1[j] + hd.W1[j] @ feat, hd.M1, hd.S1)
        macs += hd.W1.shape[1]
        lo[j] = hi[j] = h
        if step == H:
            break
        k, c = hd._certify(lo, hi)
        ops += c
        if k is not None:
            return k, True, step, macs, ops
    z = hd.B2 + hd.W2 @ lo
    return int(np.argmax(z)), False, H, macs + K * H, ops


def main():
    model = json.load(open(sys.argv[1]))
    hop = int(sys.argv[2]) if len(sys.argv) > 2 else 128
    hd = CertifiedHead(model, bound="meta", test="pair")
    H = hd.H
    # offline orders from weights only
    infl = np.abs(hd.W2).max(axis=0) * 127  # how much a hidden unit can move any logit
    orders = {"index": list(range(H)), "w2_influence": list(np.argsort(-infl, kind="stable"))}
    tune = data.recordings("tune")
    res = {}
    widths = []
    margins = []
    stats = {f"{o}|{u}": dict(n=0, cert=0, steps=[], mism=0, macs=[], ops=[]) for o in orders
             for u in ["static", "meta", "sum"]}
    for r in tune:
        x = data.quantize_signal(r["signal"], model["input_scale"])
        eng = StreamEngine(model, hop)
        eng.push(x)
        for t_end in range(1023, len(x), hop):
            frames, fmax = eng.frames_for_window(t_end)
            if t_end - 1023 < 68:
                continue
            cls, z, h = hd.full(frames)
            zs = np.sort(z)
            margins.append(int(zs[-1] - zs[-2]))
            # frame-major diagnosis: hidden-interval width with one frame remaining (newest)
            f = hd.T - 1
            widths.append(float(np.mean(fmax[f] * (hd.Pos[:, f] - hd.Neg[:, f]))))
            for o, ordr in orders.items():
                for u in ["static", "meta", "sum"]:
                    k, cert, step, macs, ops = hm_run(hd, frames, fmax, ordr, u)
                    s = stats[f"{o}|{u}"]
                    s["n"] += 1
                    s["cert"] += cert
                    s["steps"].append(step)
                    s["macs"].append(macs)
                    s["ops"].append(ops)
                    s["mism"] += int(k != cls)
    for key, s in stats.items():
        res[key] = dict(n=s["n"], cert_rate=s["cert"] / s["n"], mismatches=s["mism"],
                        hidden_units_done_mean=float(np.mean(s["steps"])),
                        head_macs_mean=float(np.mean(s["macs"])), bound_ops_mean=float(np.mean(s["ops"])))
    res["diag"] = dict(true_top2_logit_margin_median=float(np.median(margins)),
                       true_top2_logit_margin_p05=float(np.percentile(margins, 5)),
                       acc_width_one_frame_remaining_mean=float(np.mean(widths)),
                       fc1_shift=model["fc1"]["shift"], fc1_M=model["fc1"]["M"],
                       note="hidden width ~ acc_width*M/2^shift LSB of int8 hidden")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
