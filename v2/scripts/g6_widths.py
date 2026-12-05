"""G6 (E27): finite-width proof obligations of the certified head for every frozen model (worst case over all inputs).

  python g6_widths.py <out.json>
For fv2_cert_unit (WL-bit accumulators, 18-bit per-step terms, 16-bit Pos, 32-bit U accumulator, 48-bit requant
product) and for the FC2 logits (int32). Inputs range over everything the contract allows: frame values in [0,127]
(ReLU outputs), h and U in [0,127]. Each obligation is a closed-form worst case computed from the actual weights:
  uacc  = |B1_j| + 127 * sum_f Pos_jf                           < 2^31
  uprod = uacc_max * |M1|                                        < 2^47
  term  = max |coef| * 127                                       < 2^17   (coef = D or W2; |D| <= 254)
  pair  = max_p |b_k - b_m| + sum_j |D_pj| * 127                 < 2^(WL-1)   (every reachable L lies in +-this)
  class = max_k |b_k|       + sum_j |W2_kj| * 127                < 2^(WL-1)   (every reachable lo/hi)
  logit = max_k |b_k| + sum_j |W2_kj| * 127                      < 2^31
GAP models: the unit does not support them (FC1 runs on the CPU, features are frame sums); their bounds are listed
for the software certificate (features <= T*127).
"""
import json
import os
import sys

import numpy as np

V2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS = {
    "speech_flat_s1 (primary)": "models/speech_pilot/kws10_c/model_flat_s1.json",
    "speech_gap_s2": "models/speech_pilot/kws10_c_qat/model_gap_s2.json",
    "pu3_flat_s1": "models/paderborn/pu3_r1/model_flat_s1.json",
    "pu3_gap_s3": "models/paderborn/pu3_r1/model_gap_s3.json",
}
WL = 24


def main():
    res, ok_all = {}, True
    for name, p in MODELS.items():
        m = json.load(open(os.path.join(V2, p)))
        W1 = np.array(m["fc1"]["weight"], dtype=np.int64)
        B1 = np.array(m["fc1"]["bias"], dtype=np.int64)
        W2 = np.array(m["fc2"]["weight"], dtype=np.int64)
        B2 = np.array(m["fc2"]["bias"], dtype=np.int64)
        H, K = W1.shape[0], W2.shape[0]
        C = m["convs"][-1]["cout"]
        S = int(np.prod([c["s"] for c in m["convs"]]))
        T = m["arch"]["window"] // S
        gap = m["fc1"].get("input") == "frame_sum"
        if gap:
            pos = np.clip(W1, 0, None)                         # (H, C); feature c <= T * 127
            uacc = (np.abs(B1) + pos.sum(axis=1) * T * 127).max()
            posmax = int(pos.max())
        else:
            pos = np.clip(W1.reshape(H, T, C), 0, None).sum(axis=2)   # (H, T)
            uacc = (np.abs(B1) + 127 * pos.sum(axis=1)).max()
            posmax = int(pos.max())
        D = np.array([W2[k] - W2[mm] for k in range(K) for mm in range(K) if mm != k])
        DB = np.array([B2[k] - B2[mm] for k in range(K) for mm in range(K) if mm != k])
        pair = int((np.abs(DB) + 127 * np.abs(D).sum(axis=1)).max())
        cls = int((np.abs(B2) + 127 * np.abs(W2).sum(axis=1)).max())
        term = int(max(np.abs(D).max(), np.abs(W2).max()) * 127)
        uprod = int(uacc) * abs(m["fc1"]["M"])
        ob = dict(H=H, K=K, T=T, C=C, head="gap" if gap else "flat", hw_supported=not gap,
                  pos_max=posmax, pos_fits_16b=posmax < 2 ** 16,
                  uacc_max=int(uacc), uacc_fits_32b=int(uacc) < 2 ** 31,
                  uprod_max=uprod, uprod_fits_48b=uprod < 2 ** 47,
                  term_max=term, term_fits_18b=term < 2 ** 17,
                  pair_acc_max=pair, class_acc_max=cls, WL=WL,
                  pair_fits_WL=pair < 2 ** (WL - 1), class_fits_WL=cls < 2 ** (WL - 1),
                  pair_WL_needed=int(np.ceil(np.log2(pair + 1))) + 1, class_WL_needed=int(np.ceil(np.log2(cls + 1))) + 1,
                  logit_max=cls, logit_fits_32b=cls < 2 ** 31)
        ok = all(v for k, v in ob.items() if k.endswith(("_fits_16b", "_fits_32b", "_fits_48b", "_fits_18b", "_fits_WL")))
        ob["all_obligations_hold"] = bool(ok)
        ok_all &= ok
        res[name] = ob
        print(f"{name:26s} {ob['head']:4s} pair|L|<= {pair:9d} class<= {cls:9d} (WL {WL}: {ob['pair_fits_WL'] and ob['class_fits_WL']}) "
              f"uacc<= {int(uacc)} Pos<= {posmax} term<= {term} -> {'OK' if ok else 'FAIL'}")
    res["verdict"] = "PASS" if ok_all else "FAIL"
    json.dump(res, open(sys.argv[1], "w"), indent=1)
    print(res["verdict"])


if __name__ == "__main__":
    main()
