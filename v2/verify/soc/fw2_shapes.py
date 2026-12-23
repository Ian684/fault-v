"""Random model shapes through the firmware source, each over one whole period of its counters (ADR-0038). SIM, about a minute. No RTL runs here.

  python fw2_shapes.py [seed] [shapes]      writes evidence/runs/fw2_shapes_<utc>_<id>/, exit code 0 when every accepted shape is right and the control is found

The strides of three trained models, the number of frames, the hop and the build flags are drawn at random; fv2c.py decides which shapes are accepted.
Shapes in which the total stride and the number of frames are powers of two are left out: their counter only repeats after 2^32 samples, fw2_long.py runs them.
The test itself (firmware source on a PC, model of the sequencer) is the one of fw2_long.py. Weights and frames are not a trained model any more, only the counts,
the ring slots and the sums of the head are checked.
Control: the same shapes with the lines of the first trial, which overflow for windows of 32,768 samples or more.
"""
import hashlib
import json
import math
import os
import random
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from uuid import uuid4

import fw2_long
import run_soc
from wrap32 import M

HERE, V2 = run_soc.HERE, run_soc.V2
WORK = os.path.join(HERE, "work_fw2_shapes")
NAMES = ("f9", "pu3", "kws1")
SH = """cd "$1"; shift
one() { gcc -O2 -w $(cat ${1%.*}/flags) -I${1%.*} -include unistd.h ${1%.*}/${1#*.}.c -o /tmp/fw2_shapes_$1_$$ 2> $1.txt && timeout 200 /tmp/fw2_shapes_$1_$$ $PWD/${1%.*} > $1.txt 2>&1; rm -f /tmp/fw2_shapes_$1_$$; }
export -f one; printf "%s\\n" "$@" | xargs -P 12 -I{} bash -c 'one {}'
"""


def draw(rnd, models):
    while True:
        name = rnd.choice(NAMES)
        strides = [rnd.choice([s for s in range(1, c["k"] + 1) if i or s % 4 == 0]) for i, c in enumerate(models[name]["convs"])]
        S, T = math.prod(strides), rnd.choice([rnd.randint(1, 12), rnd.randint(2, 100), rnd.randint(60, 700)])
        adv, flags = rnd.randint(1, min(T, max(1, 3000 // S))), rnd.choice(["-DFAST_GAP", "-DFAST_GAP", ""])
        hops = ((T + 3) * 65536 + 2 * T) // adv + 2                # the start, one period of (t, fo) and two windows
        if (S & S - 1 or T & T - 1) and hops * (8 if flags else T) < 9e8:       # below about 20 s each
            return dict(model=name, strides=strides, frames=T, frames_per_hop=adv, flags=flags, window=S * T, hops=hops)


def main():
    seed, n = (int(a) for a in (sys.argv[1:] + ["1", "300"][len(sys.argv) - 1:]))
    text = open(os.path.join(V2, "runtime", "fw2", "fv2_main.c"), encoding="utf-8").read()
    src = {"fix": fw2_long.host_source(text, None), "trial": fw2_long.host_source(text, "trial")}
    models = {k: json.load(open(os.path.join(V2, *M[k][0].split("/")), encoding="utf-8")) for k in NAMES}
    rnd, t0 = random.Random(seed), time.time()
    shapes = [draw(rnd, models) for _ in range(n)]

    def prepare(i):
        s, d = shapes[i], os.path.join(WORK, str(i))
        os.makedirs(d, exist_ok=True)
        m = json.loads(json.dumps(models[s["model"]]))
        m["arch"]["window"] = s["window"]
        for c, stride in zip(m["convs"], s["strides"]):
            c["s"] = stride
        json.dump(m, open(os.path.join(d, "model.json"), "w"))
        r = subprocess.run([sys.executable, "-B", os.path.join(V2, "tools", "fv2c.py"), os.path.join(d, "model.json"), d, f"--hop={s['window'] // s['frames'] * s['frames_per_hop']}"],
                           capture_output=True, text=True)
        if r.returncode:
            s["rejected"] = (r.stdout + r.stderr).strip().splitlines()[-1][-120:]
            return
        open(os.path.join(d, "flags"), "w", newline="\n").write(f"{s['flags']} -DLIMIT={s['hops']}ull")
        for k, v in src.items():
            open(os.path.join(d, k + ".c"), "w", encoding="utf-8", newline="\n").write(v)
            if os.path.exists(os.path.join(WORK, f"{i}.{k}.txt")):
                os.remove(os.path.join(WORK, f"{i}.{k}.txt"))

    git = lambda *a: subprocess.run(["git", *a], cwd=V2, capture_output=True, text=True, check=True).stdout  # noqa: E731
    commit, dirty = git("rev-parse", "HEAD").strip(), git("status", "--porcelain", "--untracked-files=no").splitlines()
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(prepare, range(n)))
    ok = [i for i in range(n) if "rejected" not in shapes[i]]
    open(os.path.join(WORK, "run.sh"), "w", newline="\n").write(SH)
    subprocess.run(["wsl", "-d", "Ubuntu-D", "--", "bash", run_soc.wslpath(os.path.join(WORK, "run.sh")), run_soc.wslpath(WORK), *(f"{i}.{k}" for i in ok for k in src)], capture_output=True)
    for i in ok:
        for k in src:
            p = os.path.join(WORK, f"{i}.{k}.txt")
            shapes[i][k] = (open(p).read().strip() if os.path.exists(p) else "")[:120] or "no result"
    acc = [shapes[i] for i in ok]
    long_ = [s for s in acc if s["window"] >= 32768]
    bad = [s for s in acc if s["fix"] != f"right hops {s['hops']}"]
    trial = [s for s in acc if s["trial"].startswith("wrong")]
    found = bool(trial) and all(s["window"] >= 32768 for s in trial) and all(s["trial"].startswith(("wrong", "right")) for s in acc)
    out = os.path.join(V2, "evidence", "runs", f"fw2_shapes_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}_{uuid4().hex[:6]}")
    os.makedirs(out)
    files = [os.path.join(HERE, f) for f in ("fw2_shapes.py", "fw2_long.py", "wrap32.py", "run_soc.py")] + [os.path.join(V2, "tools", "fv2c.py"), os.path.join(V2, "runtime", "fw2", "fv2_main.c")] + \
        [os.path.join(V2, *M[k][0].split("/")) for k in NAMES]
    summary = dict(drawn=n, rejected_by_the_compiler=n - len(acc), accepted=len(acc), right=len(acc) - len(bad), fast_gap=sum(bool(s["flags"]) for s in acc),
                   frames=[min(s["frames"] for s in acc), max(s["frames"] for s in acc)], total_stride=[min(s["window"] // s["frames"] for s in acc), max(s["window"] // s["frames"] for s in acc)],
                   window=[min(s["window"] for s in acc), max(s["window"] for s in acc)], windows_from_32768=len(long_), trial_wrong=len(trial), trial_wrong_below_32768=sum(s["window"] < 32768 for s in trial))
    json.dump(dict(name="fw2_shapes", evidence_class="SIM (firmware source on a PC with a model of the sequencer, no RTL)", utc=datetime.now(timezone.utc).isoformat(), commit=commit, dirty=dirty,
                   command=f"cd v2/verify/soc; python fw2_shapes.py {seed} {n}", seconds=round(time.time() - t0), summary=summary, not_as_expected=bad, control_found=found,
                   input_sha256_lf={os.path.relpath(p, os.path.dirname(V2)).replace("\\", "/"): hashlib.sha256(open(p, "rb").read().replace(b"\r\n", b"\n")).hexdigest() for p in files}, shapes=shapes),
              open(os.path.join(out, "meta.json"), "w", encoding="utf-8", newline="\n"), indent=1)
    print(json.dumps(summary), "| not right:", len(bad), "| control found:", found, "|", os.path.basename(out))
    sys.exit(bool(bad) or not found)


if __name__ == "__main__":
    main()
