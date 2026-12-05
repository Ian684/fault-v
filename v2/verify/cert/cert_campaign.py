"""G6 (E28): build fv2-cert-v1 certificates from the RTL runs of the certified head and attack them.

  python cert_campaign.py <out.json> <set_dir> <tb_log> <model.json> <stream.npy|random> <hop> <hops> <scheme 0|1> [...]
(the last 8 arguments may repeat for several sets)

Genuine certificate per CERT run: result from the RTL status (certified, class, steps, mode); evidence from the RTL
(U computed by fv2_cert_unit, h bytes snooped from the engine); frames = the window's last-layer frames (replayed with
the oracle; the same tb run checked them bit-exactly against the RTL ring); logits when the RTL produced them (the tb
run checked them bit-exactly). Every genuine certificate must be ACCEPTed by reference/cert_checker.py.
Tampering (each must be rejected): class+1, certified flag flip on a class-only result, steps without its h
prefix entry, wrong extra step, U_j-1, U_j+1, xmax_f-1,
h bit flip, frames hash, model hash, format version, logits+1, fabricated logits on a class-only result, other window's
frames. Mutations that keep the certificate truthful (relabelled scheme, a correct extra step) are not attacks and are
excluded.
"""
import copy
import hashlib
import json
import os
import random
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(V2, "reference"))
from oracle import Oracle  # noqa: E402  (frame replay only)
import cert_checker as cc  # noqa: E402


def build(set_dir, log, mpath, spath, hop, hops, scheme):
    mbytes = open(mpath, "rb").read()
    model = json.loads(mbytes)
    K = len(model["fc2"]["weight"])
    if spath == "random":
        x = np.random.default_rng(5).integers(-60, 61, hops * hop + 64).astype(np.int64)
    else:
        x = np.load(spath).astype(np.int64)
    txt = open(log).read()
    stat = {int(h): int(v, 16) for h, v in re.findall(r"^STAT hop(\d+) ([0-9a-f]+)", txt, re.M)}
    # unwritten h bytes (FC1 aborted before they were produced) print as x; only h[:steps] is ever used
    ev = {int(h): (list(map(int, u.split())), [int(t) if t.isdigit() else -1 for t in hs.split()])
          for h, u, hs in re.findall(r"^CERTEV hop(\d+) U ([\d ]+) H ([\dx ]+)$", txt, re.M)}
    oracle = Oracle(model)
    certs = []
    for h in sorted(stat):
        v = stat[h]
        t_end = h * hop + hop - 1
        ref = oracle.window(x[:t_end + 1], t_end)
        frames = [[int(c) for c in col] for col in ref["frames"].T]      # T x C, oldest first
        U, hb = ev[h]
        steps = (v >> 16) & 0xFF
        certified = bool(v & 4)
        logits = [int(z) for z in ref["logits"]] if v & 0x40 else None
        cls = (v >> 8) & 0xF if certified else int(np.argmax(ref["logits"]))
        cert = dict(format=cc.FORMAT, model_sha256=hashlib.sha256(mbytes).hexdigest(),
                    scheme="pair" if scheme == 0 else "class", mode="class" if v & 2 else "full", window_end=t_end,
                    frames_sha256=cc.frames_sha256(frames),
                    result=dict(certified=certified, **{"class": cls}, steps=steps, logits=logits),
                    evidence=dict(xmax=[max(f) for f in frames], U=U, h_prefix=hb[:steps]))
        certs.append((h, frames, cert))
    return mbytes, K, certs


def attacks(cert, K, rng, other_frames):
    a = []
    def mut(name, f):
        c = copy.deepcopy(cert)
        f(c)
        a.append((name, c))
    r, e = cert["result"], cert["evidence"]
    mut("class+1", lambda c: c["result"].__setitem__("class", (r["class"] + 1) % K))
    if r["logits"] is None:                       # class-only result: dropping "certified" leaves no valid output
        mut("certified_flip", lambda c: c["result"].__setitem__("certified", not r["certified"]))
    if r["steps"] > 0:
        mut("steps_len_mismatch", lambda c: c["result"].__setitem__("steps", r["steps"] - 1))
    if r["steps"] < len(e["U"]):
        mut("wrong_extra_step", lambda c: (c["result"].__setitem__("steps", r["steps"] + 1),
                                           c["evidence"]["h_prefix"].append(128)))
    j = rng.randrange(len(e["U"]))
    mut("U-1", lambda c: c["evidence"]["U"].__setitem__(j, e["U"][j] - 1))
    mut("U+1", lambda c: c["evidence"]["U"].__setitem__(j, e["U"][j] + 1))
    f = rng.randrange(len(e["xmax"]))
    mut("xmax-1", lambda c: c["evidence"]["xmax"].__setitem__(f, e["xmax"][f] - 1))
    if r["steps"] > 0:
        q = rng.randrange(r["steps"])
        mut("h_bitflip", lambda c: c["evidence"]["h_prefix"].__setitem__(q, e["h_prefix"][q] ^ 1))
    mut("frames_hash", lambda c: c.__setitem__("frames_sha256", ("0" if cert["frames_sha256"][0] != "0" else "1") + cert["frames_sha256"][1:]))
    mut("model_hash", lambda c: c.__setitem__("model_sha256", "f" * 64))
    mut("format", lambda c: c.__setitem__("format", "fv2-cert-v2"))
    if r["logits"] is not None:
        mut("logits+1", lambda c: c["result"]["logits"].__setitem__(0, r["logits"][0] + 1))
    else:
        mut("fabricated_logits", lambda c: c["result"].__setitem__("logits", [0] * K))
    return a, ("other_frames", cert, other_frames)


def weakenings(cert):
    """Truthful weaker claims (not attacks): the checker may accept them; their outcomes are reported separately."""
    w = []
    r = cert["result"]
    if r["logits"] is not None and r["certified"]:
        c = copy.deepcopy(cert); c["result"]["certified"] = False; w.append(("uncertify_with_exact_logits", c))
    if r["steps"] > 0 and r["certified"]:
        c = copy.deepcopy(cert); c["result"]["steps"] -= 1; c["evidence"]["h_prefix"].pop(); w.append(("drop_last_step", c))
    return w


def main():
    out = sys.argv[1]
    args = sys.argv[2:]
    rng = random.Random(20261204)
    summary = dict(sets=[], genuine=0, genuine_accepted=0, attacks=0, attacks_rejected=0, by_attack={}, by_verdict={},
                   failures=[], weakenings={})
    for i in range(0, len(args), 7):
        set_dir, log, mpath, spath, hop, hops, scheme = args[i:i + 7]
        mbytes, K, certs = build(set_dir, log, mpath, spath, int(hop), int(hops), int(scheme))
        summary["sets"].append(dict(set=set_dir, certs=len(certs)))
        for n, (h, frames, cert) in enumerate(certs):
            v, why = cc.check(mbytes, frames, cert)
            summary["genuine"] += 1
            if v == "ACCEPT":
                summary["genuine_accepted"] += 1
            else:
                summary["failures"].append(dict(set=set_dir, hop=h, kind="genuine_rejected", why=why))
            for name, c in weakenings(cert):
                v, why = cc.check(mbytes, frames, c)
                b = summary["weakenings"].setdefault(name, dict(n=0, accepted=0))
                b["n"] += 1
                b["accepted"] += v == "ACCEPT"
            other = certs[(n + 1) % len(certs)][1]
            muts, (oname, ocert, oframes) = attacks(cert, K, rng, other)
            runs = [(name, c, frames) for name, c in muts]
            if oframes != frames:
                runs.append((oname, ocert, oframes))
            for name, c, fr in runs:
                v, why = cc.check(mbytes, fr, c)
                summary["attacks"] += 1
                b = summary["by_attack"].setdefault(name, dict(n=0, rejected=0))
                b["n"] += 1
                summary["by_verdict"][v] = summary["by_verdict"].get(v, 0) + 1
                if v != "ACCEPT":
                    summary["attacks_rejected"] += 1
                    b["rejected"] += 1
                else:
                    summary["failures"].append(dict(set=set_dir, hop=h, kind=name, why="ACCEPTED"))
    summary["verdict"] = "PASS" if (summary["genuine"] == summary["genuine_accepted"] and
                                    summary["attacks"] == summary["attacks_rejected"]) else "FAIL"
    json.dump(summary, open(out, "w"), indent=1)
    print(json.dumps({k: summary[k] for k in ("genuine", "genuine_accepted", "attacks", "attacks_rejected", "by_verdict", "weakenings", "verdict")}))
    for f in summary["failures"][:5]:
        print(f)


if __name__ == "__main__":
    main()
