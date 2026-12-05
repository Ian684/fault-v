"""G7 (E32): compiler acceptance / rejection tests for tools/fv2c.py (ABI v1, spec/abi_v1.md).

  python test_fv2c.py [--tool=path/to/fv2c.py]      -> prints one line per case and ALL PASS / FAILED

Accepted cases: the frozen models compile, and the layout is checked independently of the compiler: every blob lies
inside DMEM-model [0, 4096 - FW/4) or the scratchpad [4096, 5120), blobs do not overlap, the firmware region is 0 in
dmem.hex, ring capacities equal Theorem R §5 (rounded so C*fb % 4 == 0) and are < 2^(W-2).
Rejected cases: over capacity by 16 B (speech flat needs 16,976 B; --fw-bytes=3520 leaves 16,960 B), unsupported graph (s > k), hop not a multiple of the total stride, index width
too small for a ring, more than 16 classes. Each must exit 2 with status REJECTED.
"""
import copy
import json
import os
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(os.path.dirname(HERE))
PY = sys.executable
SP = os.path.join(V2, "models", "speech_pilot", "kws10_c", "model_flat_s1.json")
SPG = os.path.join(V2, "models", "speech_pilot", "kws10_c_qat", "model_gap_s2.json")
F9 = os.path.join(V2, "models", "cwru_pilot", "fault9_v1", "model_gap_s2.json")
PUF = os.path.join(V2, "models", "paderborn", "pu3_r1", "model_flat_s1.json")


def run(tool, model_path, out, *args):
    r = subprocess.run([PY, tool, model_path, out, *args], capture_output=True, text=True)
    man = json.load(open(os.path.join(out, "manifest.json")))
    return r.returncode, man


def check_layout(man, out, model, fw_bytes, W):
    errs = []
    lim = 4096 - fw_bytes // 4
    spans = []
    for b in man["blobs"]:
        a, n = b["word"], b["words"]
        ok = (0 <= a and a + n <= lim) or (4096 <= a and a + n <= 5120)
        if not ok:
            errs.append(f"blob {b['name']} [{a},{a + n}) outside the model regions")
        spans.append((a, a + n, b["name"]))
    spans.sort()
    for (a0, e0, n0), (a1, e1, n1) in zip(spans, spans[1:]):
        if a1 < e0:
            errs.append(f"overlap {n0} / {n1}")
    dm = [int(l, 16) for l in open(os.path.join(out, "dmem.hex"))]
    if any(dm[lim:]):
        errs.append("firmware region not empty in dmem.hex")
    convs = model["convs"]
    hop, S = man["hop"], man["S"]
    cum, new = 1, [hop]
    for c in convs:
        cum *= c["s"]
        new.append(hop // cum)
    for l, R in enumerate(man["rings"]):
        C = new[l] + convs[l]["k"] - convs[l]["s"] if l < len(convs) else man["T"]
        fb = 1 if l == 0 else convs[l - 1]["cout"]
        while (C * fb) % 4:
            C += 1
        if R["C"] != C or R["fb"] != fb:
            errs.append(f"ring {l}: C={R['C']} fb={R['fb']}, Theorem R gives C={C} fb={fb}")
        if R["C"] >= 2 ** (W - 2):
            errs.append(f"ring {l}: C={R['C']} >= 2^(W-2)")
    return errs


def main():
    opt = {a.split("=")[0][2:]: a.split("=")[1] for a in sys.argv[1:] if a.startswith("--") and "=" in a}
    tool = os.path.abspath(opt["tool"]) if opt.get("tool") else os.path.join(V2, "tools", "fv2c.py")
    tmp = tempfile.mkdtemp(prefix="fv2c_test_")
    fails = 0

    def tmp_model(src, mutate, name):
        m = json.load(open(src))
        m = copy.deepcopy(m)
        mutate(m)
        p = os.path.join(tmp, name + ".json")
        json.dump(m, open(p, "w"))
        return p

    accept = [("speech_flat_primary", SP, ["--hop=256"], 2048, 16), ("speech_gap", SPG, ["--hop=256"], 2048, 16),
              ("fault9_gap_p4", F9, ["--hop=128", "--P=4"], 2048, 16), ("pu3_flat", PUF, ["--hop=512"], 2048, 16),
              ("speech_flat_fw1024", SP, ["--hop=256", "--fw-bytes=1024"], 1024, 16),
              ("speech_flat_fw3456_tight", SP, ["--hop=256", "--fw-bytes=3456"], 3456, 16)]
    for name, mp, args, fw, W in accept:
        out = os.path.join(tmp, name)
        rc, man = run(tool, mp, out, *args)
        errs = [] if rc == 0 and man.get("status") == "OK" else [f"rc={rc} {man.get('reason', '')}"]
        if not errs:
            errs = check_layout(man, out, json.load(open(mp)), fw, W)
        fails += bool(errs)
        print(f"ACCEPT {name}: {'ok' if not errs else 'FAIL ' + '; '.join(errs)}")

    def s_gt_k(m):
        m["convs"][0]["s"] = m["convs"][0]["k"] + 1

    def many_classes(m):
        W2 = np.array(m["fc2"]["weight"])
        m["fc2"]["weight"] = np.concatenate([W2, W2]).tolist()
        m["fc2"]["bias"] = list(m["fc2"]["bias"]) * 2

    reject = [("over_capacity_16B", SP, ["--hop=256", "--fw-bytes=3520"]),
              ("s_greater_than_k", tmp_model(F9, s_gt_k, "s_gt_k"), ["--hop=128"]),
              ("hop_not_multiple_of_S", SP, ["--hop=200"]),
              ("index_width_too_small", SP, ["--hop=256", "--W=9"]),
              ("more_than_16_classes", tmp_model(F9, many_classes, "k18"), ["--hop=128"])]
    for name, mp, args in reject:
        out = os.path.join(tmp, name)
        rc, man = run(tool, mp, out, *args)
        ok = rc == 2 and man.get("status") == "REJECTED"
        fails += not ok
        print(f"REJECT {name}: {'ok (' + man.get('reason', '')[:90] + ')' if ok else 'FAIL rc=' + str(rc)}")
    print("ALL PASS" if fails == 0 else f"FAILED {fails}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
