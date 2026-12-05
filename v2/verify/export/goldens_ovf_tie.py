"""E08 overflow / tie goldens.

RQNT8 (spec: y = clamp_int8(round_half_away_from_zero(acc * M / 2^sh))) is checked on a directed set built from the
spec with exact rational arithmetic (fractions.Fraction), independent of every implementation:
  - exact rounding ties (+/- k*2^sh +/- 2^(sh-1)) and their neighbours, for every sh in 0..31 (fv2c range);
  - saturation edges: results 126.5 / 127 / 127.5 / 128 and -127.5 / -128 / -128.5 / -129;
  - extreme accumulators: +/-(2^31-1), -2^31 with M = 1 and M = 2^15-1 (fv2c range 0 < M < 2^15).
Implementations under test: reference/oracle.py rqnt8, runtime/stream_sim.py rqnt8_vec, runtime/c/fv2_ref.c fv2_rqnt8
(compiled with gcc in WSL). Argmax tie goldens: oracle-level rule "lowest index wins" (np.argmax) on directed logit
vectors with 2..all-way ties, including INT32 extremes.
Negative controls: round-half-to-even and truncation must each FAIL on the tie set, and dropping the clamp must FAIL on
the saturation set; otherwise the golden set is too weak.
Usage: python goldens_ovf_tie.py <out_dir>
"""
import json
import os
import subprocess
import sys
from fractions import Fraction

import numpy as np

V2 = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(V2, "reference"), os.path.join(V2, "runtime")]
import oracle  # noqa: E402
import stream_sim  # noqa: E402


def spec(acc, M, sh):
    q = Fraction(acc * M, 2 ** sh)
    mag = abs(q)
    r = int(mag) + (1 if mag - int(mag) >= Fraction(1, 2) else 0)
    v = -r if q < 0 else r
    return max(-128, min(127, v))


def vectors():
    V = set()
    for sh in range(32):
        h = (1 << (sh - 1)) if sh else 0
        for M in (1, 3, 12345, 2 ** 15 - 1):
            for k in (0, 1, 2, 5, 63, 126, 127, 128, 200):
                for base in (k << sh, -(k << sh)):
                    for d in ((h - 1, h, h + 1) if sh else (0,)):
                        for sgn in (1, -1):
                            s = base + sgn * d  # target scaled value acc*M
                            if s % M == 0 and abs(s // M) < 2 ** 31:
                                V.add((s // M, M, sh, "tie" if sh and d == h else "near"))
                if sh == 0:
                    continue
    # saturation edges (results at +-127.5, 128, -128.5, -129 etc.) for several shifts
    for sh in (0, 1, 4, 8, 15, 20):
        for M in (1, 2 ** 15 - 1):
            for num in (253, 254, 255, 256, 257, -255, -256, -257, -258, -259):  # value*2 = num
                s = Fraction(num, 2) * 2 ** sh
                if s.denominator == 1 and int(s) % M == 0 and abs(int(s) // M) < 2 ** 31:
                    V.add((int(s) // M, M, sh, "sat"))
    for acc in (2 ** 31 - 1, -(2 ** 31 - 1), -(2 ** 31), 2 ** 30, -(2 ** 30)):
        for M in (1, 2 ** 15 - 1):
            for sh in (0, 1, 16, 31):
                V.add((acc, M, sh, "extreme"))
    return sorted(V, key=lambda v: (v[3], v[2], v[1], v[0]))


C_HARNESS = r'''
#include <stdio.h>
#include <stdint.h>
int32_t fv2_rqnt8(int64_t acc, int32_t M, int32_t sh);
int main(void) { long long a; int M, sh; while (scanf("%lld %d %d", &a, &M, &sh) == 3) printf("%d\n", fv2_rqnt8(a, M, sh)); return 0; }
'''


def wsl_path(p):
    p = os.path.abspath(p).replace("\\", "/")
    return "/mnt/" + p[0].lower() + p[2:]


def run_c(vecs, out):
    h = os.path.join(out, "rq_harness.c")
    open(h, "w").write(C_HARNESS)
    inp = os.path.join(out, "rq_in.txt")
    open(inp, "w").write("".join(f"{a} {M} {sh}\n" for a, M, sh, _ in vecs))
    src = wsl_path(os.path.join(V2, "runtime", "c", "fv2_ref.c"))
    exe = wsl_path(os.path.join(out, "rq_harness"))
    sh = (f"gcc -O2 -Wall -Werror -I{os.path.dirname(src)} -o {exe} {wsl_path(h)} {src} && "
          f"{exe} < {wsl_path(inp)} && gcc --version | head -1 >&2")
    p = subprocess.run(["wsl", "-d", "Ubuntu-D", "--", "bash", "-c", sh], capture_output=True, text=True)
    if p.returncode:
        raise SystemExit("C harness failed: " + p.stderr)
    return [int(x) for x in p.stdout.split()], p.stderr.strip()


def half_even(acc, M, sh):
    q = Fraction(acc * M, 2 ** sh)
    return max(-128, min(127, round(q)))  # Python round(): half to even


def trunc(acc, M, sh):
    q = Fraction(acc * M, 2 ** sh)
    return max(-128, min(127, int(q)))


def noclamp(acc, M, sh):
    q = Fraction(acc * M, 2 ** sh)
    mag = abs(q); r = int(mag) + (1 if mag - int(mag) >= Fraction(1, 2) else 0)
    return -r if q < 0 else r


def argmax_goldens():
    I32 = (2 ** 31 - 1, -(2 ** 31))
    cases = [
        ([5, 5, 1, 0], 0), ([1, 7, 7, 7], 1), ([0, 0, 0, 0], 0), ([-3, -3, -3, -4], 0),
        ([I32[1], I32[1], I32[1]], 0), ([I32[0], 0, I32[0]], 0), ([I32[1], I32[0], I32[0], I32[0]], 1),
        ([-1, -2, 4, 3, 4, 4, 4, 4, 4, 4], 2), (list(range(10))[::-1], 0), ([9] * 10, 0), ([1, 2, 3, 4, 4], 3),
    ]
    res = []
    for z, want in cases:
        np_idx = int(np.argmax(np.array(z, dtype=np.int64)))
        # firmware rule (runtime/fw2/fv2_main.c: `if (z > logits[best]) best = k;`), replayed in Python
        best = 0
        for k in range(len(z)):
            if z[k] > z[best]:
                best = k
        res.append(dict(logits=z, expected=want, np_argmax=np_idx, fw_rule=best, ok=np_idx == want == best))
    return res


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    vecs = vectors()
    exp = [spec(a, M, sh) for a, M, sh, _ in vecs]
    got_or = [oracle.rqnt8(a, M, sh) for a, M, sh, _ in vecs]
    got_ss = [int(stream_sim.rqnt8_vec(np.array([a], dtype=np.int64), M, sh)[0]) for a, M, sh, _ in vecs]
    got_c, cc = run_c(vecs, out)
    kinds = {}
    for v in vecs:
        kinds[v[3]] = kinds.get(v[3], 0) + 1
    mism = {n: [i for i in range(len(vecs)) if g[i] != exp[i]] for n, g in
            (("oracle", got_or), ("stream_sim", got_ss), ("c_fv2_ref", got_c))}
    ties = [i for i, v in enumerate(vecs) if v[3] == "tie"]
    sat = [i for i, v in enumerate(vecs) if v[3] in ("sat", "extreme")]
    neg = {
        "half_even_on_ties": sum(half_even(*vecs[i][:3]) != exp[i] for i in ties),
        "truncate_on_ties": sum(trunc(*vecs[i][:3]) != exp[i] for i in ties),
        "no_clamp_on_saturation": sum(noclamp(*vecs[i][:3]) != exp[i] for i in sat),
    }
    am = argmax_goldens()
    ok = (all(not m for m in mism.values()) and all(n > 0 for n in neg.values()) and all(c["ok"] for c in am)
          and len(got_c) == len(vecs))
    with open(os.path.join(out, "rqnt8_goldens.txt"), "w") as f:
        f.write("# acc M sh kind expected\n")
        for (a, M, sh, k), e in zip(vecs, exp):
            f.write(f"{a} {M} {sh} {k} {e}\n")
    summ = dict(verdict="PASS" if ok else "FAIL", rqnt8_vectors=len(vecs), by_kind=kinds,
                mismatches={k: len(v) for k, v in mism.items()}, first_mismatch={k: [vecs[i] for i in v[:5]] for k, v in mism.items()},
                negative_controls_detected=neg, argmax_cases=am, c_compiler=cc,
                expected_value_histogram={str(x): exp.count(x) for x in (-128, -127, 0, 126, 127)})
    json.dump(summ, open(os.path.join(out, "goldens_result.json"), "w"), indent=1)
    print(json.dumps({k: summ[k] for k in ("verdict", "rqnt8_vectors", "by_kind", "mismatches", "negative_controls_detected")}))
    print("argmax", sum(c["ok"] for c in am), "/", len(am))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
