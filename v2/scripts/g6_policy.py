"""G6 (E30): bound schemes x cost policies on the real speech tune stream (primary model, hop 256), from the RTL runs.

  python g6_policy.py <out.json> <tb_log_pair> <tb_log_class> <model.json> <stream.npy> <hops>
Measured per window (SIM, fv2_seq, P=1): head cycles of
  plain : DENSE_RING FC1 + FC2 (no bound work)                      -> policy ALWAYS_FULL
  full  : CERT in full mode (U, box, FC1, FC2; certified flag only)  -> policy CERT_FULL
  cls   : CERT in class-only mode (early exit when certified)        -> policy FIXED_CLASS
DYNAMIC: run CERT class-only only if the previous window exited early, else plain (costs from the measured classes).
ORACLE_HINDSIGHT (ideal upper bound, not implementable): per window the first certifiable unit s from Theorem C with
the window's true U (scheme as given), cost = plain FC1 * s/H (no bound work), FC2 skipped when certifiable; else plain.
Hop-level effect: hop cycles of the G5 stream run (14,590 at P=1) with the head replaced by each policy's head.
"""
import json
import re
import statistics
import sys

import numpy as np

sys.path.insert(0, "reference")
sys.path.insert(0, "verify/state")
from oracle import Oracle, relu_rqnt8  # noqa: E402
from gen_cert import cert_trace  # noqa: E402

HOP_G5 = 14590      # steady hop cycles, speech, P=1, plain head (G5, ADR-0020)


def marks(log):
    t = open(log).read()
    m = re.findall(r"^MARK (\w+?)(\d+) cycles=(\d+)", t, re.M)
    d = {}
    for tag, h, c in m:
        d.setdefault(tag, {})[int(h)] = int(c)
    stat = {int(h): int(v, 16) for h, v in re.findall(r"^STAT hop(\d+) ([0-9a-f]+)", t, re.M)}
    return d, stat


def main():
    out, lp, lc, mpath, spath, hops = sys.argv[1:7]
    model = json.load(open(mpath))
    x = np.load(spath).astype(np.int64)
    oracle = Oracle(model)
    W1 = np.array(model["fc1"]["weight"]); B1 = np.array(model["fc1"]["bias"])
    W2 = np.array(model["fc2"]["weight"]); B2 = np.array(model["fc2"]["bias"])
    H = W1.shape[0]; C = model["convs"][-1]["cout"]; T = W1.shape[1] // C
    Pos = np.clip(W1.reshape(H, T, C), 0, None).sum(axis=2)
    res = {}
    for scheme, log in ((0, lp), (1, lc)):
        mk, stat = marks(log)
        plain = list(mk.get("plain", {}).values())
        full = list(mk.get("full", {}).values())
        cls = mk.get("cls", {})
        early = {h: bool(stat[h] & 8) for h in cls if h in stat}
        plain_med = statistics.median(plain)
        # oracle hindsight with the true first certifiable step per window
        fc1_plain = plain_med * 0.97            # FC2 is ~3% of the plain head (G4 jobs: 2,074 vs 57 cycles)
        ideal, firsts = [], []
        for h in range(int(hops)):
            t_end = h * 256 + 255
            ref = oracle.window(x[:t_end + 1], t_end)
            xmax = ref["frames"].max(axis=0)
            U = np.array([relu_rqnt8(int(B1[j] + (xmax * Pos[j]).sum()), model["fc1"]["M"], model["fc1"]["shift"]) for j in range(H)])
            tr = cert_trace(np.array(ref["hidden"]), U, W2, B2, scheme)
            s = next((i for i, c in enumerate(tr) if c is not None), None)
            firsts.append(s)
            ideal.append(fc1_plain * s / H if s is not None else plain_med)
        # dynamic: try the certificate only after an early exit (needs the measured class-only cost per outcome)
        cls_cost = list(cls.values())
        cls_med = statistics.median(cls_cost) if cls_cost else None
        dyn, prev_early = [], False
        for h in sorted(cls):
            dyn.append(cls[h] if prev_early else plain_med)
            prev_early = early.get(h, False)
        pol = dict(ALWAYS_FULL=plain_med, CERT_FULL=statistics.median(full) if full else None, FIXED_CLASS=cls_med,
                   DYNAMIC=statistics.mean(dyn) if dyn else None, ORACLE_HINDSIGHT=statistics.mean(ideal))
        hop = {k: (HOP_G5 - plain_med + v) if v is not None else None for k, v in pol.items()}
        res["pair" if scheme == 0 else "class"] = dict(
            head_cycles=pol, hop_cycles=hop,
            speedup_vs_always_full_hop={k: round(hop["ALWAYS_FULL"] / v, 4) for k, v in hop.items() if v},
            class_windows=len(cls), early_exits=sum(early.values()),
            first_certifiable_unit_hist=np.bincount([f for f in firsts if f is not None], minlength=H + 1).tolist(),
            never_certifiable=sum(f is None for f in firsts), windows=len(firsts))
        print(scheme, json.dumps(res["pair" if scheme == 0 else "class"]["head_cycles"]),
              json.dumps(res["pair" if scheme == 0 else "class"]["speedup_vs_always_full_hop"]))
    json.dump(res, open(out, "w"), indent=1)


if __name__ == "__main__":
    main()
