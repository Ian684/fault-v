"""Reduced-model exhaustive soundness check of the hidden-major pairwise-margin certificate (G0 evidence, not E31).

Domain (finite, fully enumerated): K=3 classes, H=2 hidden units, W2 in {-1,0,1}^(3x2), b2 in {-1,0,1}^3,
U_j in {0..3}, h_j in {0..U_j}, both processing orders, certificate checked at step 0 (box only) and step 1.
Claim checked: whenever class k is certified, k == argmax(b2 + W2 h) with the lowest-index tie rule.
Also counts how often certification happens (non-vacuity) and runs a deliberately unsound variant (>=) that
MUST produce counterexamples (negative control).
"""
import itertools
import json
import sys

K, H = 3, 2
PAIRS = [(k, m) for k in range(K) for m in range(K) if k != m]


def ref_argmax(z):
    best = 0
    for k in range(1, K):
        if z[k] > z[best]:
            best = k
    return best


def certify(b, W, lo, hi, strict=True):
    for k in range(K):
        ok = True
        for m in range(K):
            if m == k:
                continue
            L = (b[k] - b[m]) + sum(min((W[k][j] - W[m][j]) * lo[j], (W[k][j] - W[m][j]) * hi[j]) for j in range(H))
            if not (L > 0 if strict else L >= 0):
                ok = False
                break
        if ok:
            return k
    return None


def main():
    vals = (-1, 0, 1)
    checked = cert = unsound = neg_unsound = 0
    example = None
    for Wflat in itertools.product(vals, repeat=K * H):
        W = [Wflat[k * H:(k + 1) * H] for k in range(K)]
        for b in itertools.product(vals, repeat=K):
            for U in itertools.product(range(4), repeat=H):
                for h in itertools.product(*[range(u + 1) for u in U]):
                    z = [b[k] + sum(W[k][j] * h[j] for j in range(H)) for k in range(K)]
                    truth = ref_argmax(z)
                    states = [([0] * H, list(U))]
                    for first in range(H):
                        lo, hi = [0] * H, list(U)
                        lo[first] = hi[first] = h[first]
                        states.append((lo, hi))
                    for lo, hi in states:
                        checked += 1
                        k = certify(b, W, lo, hi)
                        if k is not None:
                            cert += 1
                            if k != truth:
                                unsound += 1
                                example = example or dict(W=W, b=b, U=U, h=h, lo=lo, hi=hi, k=k, truth=truth)
                        kn = certify(b, W, lo, hi, strict=False)
                        if kn is not None and kn != truth:
                            neg_unsound += 1
    res = dict(domain="K=3,H=2,W2,b2 in {-1,0,1},U in 0..3,h in 0..U, steps 0..1, both orders",
               states_checked=checked, certified=cert, unsound_certificates=unsound, counterexample=example,
               negative_control_nonstrict_unsound=neg_unsound,
               verdict="PASS" if unsound == 0 and cert > 0 and neg_unsound > 0 else "FAIL")
    print(json.dumps(res, indent=1))
    if len(sys.argv) > 1:
        json.dump(res, open(sys.argv[1], "w"), indent=1)


if __name__ == "__main__":
    main()
