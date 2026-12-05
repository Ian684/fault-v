"""G7 (E33): new verification campaign for the 2.0 streaming datapath (fv2_seq + fv2_dot_engine2 RTL).

  python e33_campaign.py gen     # generate the registered sets (parallel), work_e33*/
  python e33_campaign.py count   # after run_seq.ps1 on every set: totals -> evidence/g7/e33_counts.json

Definitions (no double counting; only these sets count, the G5/G6 sets are not included):
  case  = one hop of one stream whose outputs are compared with Oracle.window() (FULL recomputation of the window
          from the raw samples, no reuse) -- a hop is counted once even though it checks many words.
  check = one 32-bit memory word compared by the testbench (K line): every packed word of the T last-layer frames at
          their ring slots, every hidden word and every logit (flat heads). Counted from the testbench's own
          "checks=" total, so a word is one check however many MACs produced it.
  MACs covered = engine MACs of the windows whose results were compared (reported, not counted as checks).
Every set: new seed / stream, an EPOCH discontinuity and a hardware reset in the middle, so the reuse state is
rebuilt; widths W = 9, 10, 16 make the W-bit indices wrap many times over the long streams.
"""
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(os.path.dirname(HERE))
PY = sys.executable
M = "../../models/"
SP_TUNE = r"E:\Codex\Fault_V2_Diamond\data\derived\speech_tune_stream.npy"   # tune split (outside the repo)
F9_REAL = "../../fpga/fw_v1/build/stream_gap.npy"
# name, P, model, stream, hop, W, hops, epoch_at, reset_at, seed
SETS = [
    ("e33spf_p1", 1, M + "speech_pilot/kws10_c/model_flat_s1.json", "random", 256, 10, 900, 450, 60, 101),
    ("e33spf_p4", 4, M + "speech_pilot/kws10_c/model_flat_s1.json", "random", 256, 10, 900, 300, 60, 102),
    ("e33spf_p1_w16", 1, M + "speech_pilot/kws10_c/model_flat_s1.json", "random", 256, 16, 900, 500, 60, 103),
    ("e33spr_p1", 1, M + "speech_pilot/kws10_c/model_flat_s1.json", SP_TUNE, 256, 10, 150, 100, 20, 104),
    ("e33spg_p1", 1, M + "speech_pilot/kws10_c_qat/model_gap_s2.json", "random", 256, 10, 900, 400, 60, 105),
    ("e33spg_p4", 4, M + "speech_pilot/kws10_c_qat/model_gap_s2.json", "random", 256, 10, 900, 450, 60, 106),
    ("e33f9g_p1", 1, M + "cwru_pilot/fault9_v1/model_gap_s2.json", "random", 128, 10, 1200, 600, 80, 107),
    ("e33f9g_p1_w9", 1, M + "cwru_pilot/fault9_v1/model_gap_s2.json", "random", 128, 9, 1200, 500, 80, 108),
    ("e33f9g_p4", 4, M + "cwru_pilot/fault9_v1/model_gap_s2.json", "random", 128, 10, 1200, 700, 80, 109),
    ("e33f9r_p1", 1, M + "cwru_pilot/fault9_v1/model_gap_s2.json", F9_REAL, 128, 10, 40, 25, 10, 110),
    ("e33f9f_p1", 1, M + "cwru_pilot/fault9_v1/model_flat_s1.json", "random", 128, 10, 1000, 500, 60, 111),
    ("e33f9f_p1_w16", 1, M + "cwru_pilot/fault9_v1/model_flat_s3.json", "random", 128, 16, 1000, 400, 60, 112),
    ("e33puf_p1_w16", 1, M + "paderborn/pu3_r1/model_flat_s1.json", "random", 512, 16, 700, 350, 40, 113),
    ("e33pug_p1_w16", 1, M + "paderborn/pu3_r1/model_gap_s3.json", "random", 512, 16, 700, 300, 40, 114),
]


def gen_one(s):
    name, P, model, stream, hop, W, hops, ep, rs, seed = s
    r = subprocess.run([PY, os.path.join(HERE, "gen_stream.py"), f"work_{name}", str(P), model, stream, f"--hop={hop}",
                        f"--W={W}", f"--hops={hops}", f"--epoch-at={ep}", f"--reset-at={rs}", f"--seed={seed}"],
                       cwd=HERE, capture_output=True, text=True)
    return name, r.returncode, (r.stdout + r.stderr)[-400:]


def main():
    if sys.argv[1] == "gen":
        with ThreadPoolExecutor(int(os.environ.get("JOBS", 6))) as ex:
            for name, rc, out in ex.map(gen_one, SETS):
                print(name, "rc", rc, out.strip().splitlines()[-1] if out.strip() else "")
        return
    tot = dict(sets=0, cases=0, checks=0, frames_words=0, logit_words=0, epochs=0, resets=0, macs_covered=0)
    rows = []
    for s in SETS:
        name = s[0]
        meta = json.load(open(os.path.join(HERE, f"work_{name}", "meta.json")))
        log = open(os.path.join(HERE, f"seq_{name}.log")).read()
        m = re.search(r"^(ALL PASS|FAILED).*?checks=(\d+)", log, re.M)
        model = json.load(open(os.path.join(HERE, s[2])))
        macs = window_macs(model)
        row = dict(set=name, verdict=m.group(1) if m else "NO_RESULT", tb_checks=int(m.group(2)) if m else 0,
                   cases=meta["hops_checked"], P=meta["P"], W=meta["W"], hop=meta["hop"], model=s[2], stream=s[3],
                   seed=s[9], epochs=meta["epochs"], resets=meta["resets"], macs_per_window=macs)
        rows.append(row)
        tot["sets"] += 1
        tot["cases"] += row["cases"]
        tot["checks"] += row["tb_checks"]
        tot["frames_words"] += meta["frames_words"]
        tot["logit_words"] += meta["logit_words"]
        tot["epochs"] += meta["epochs"]
        tot["resets"] += meta["resets"]
        tot["macs_covered"] += macs * row["cases"]
    tot["all_pass"] = all(r["verdict"] == "ALL PASS" for r in rows)
    tot["meets_10k_cases"] = tot["cases"] >= 10000
    tot["meets_1M_checks"] = tot["checks"] >= 1000000
    out = os.path.join(V2, "evidence", "g7")
    os.makedirs(out, exist_ok=True)
    json.dump(dict(definitions=__doc__, totals=tot, sets=rows), open(os.path.join(out, "e33_counts.json"), "w"), indent=1)
    print(json.dumps(tot, indent=1))


def window_macs(model):
    """MACs of one full window (all conv frames of the window + head), for the 'MACs covered' figure."""
    L, cin, n = model["arch"]["window"], 1, 0
    for c in model["convs"]:
        L = L // c["s"]                       # causal padding: frames = samples / stride
        n += L * c["cout"] * c["k"] * cin
        cin = c["cout"]
    import numpy as np
    W1 = np.array(model["fc1"]["weight"])
    W2 = np.array(model["fc2"]["weight"])
    return int(n + W1.size + W2.size)


if __name__ == "__main__":
    main()
