"""Prepares a session of the fw2 board run on the PC: firmware images, streams and session.json (board_host.py runs it, check.py judges the receipts).

  python prepare.py <k4|h2t> <sim|free|long|rehearsal> <folder>      one at a time: it builds in the work folders of wrap32.py

sim        the cases of ../soc/wrap32.py: exactly the images and the stream of the RTL simulation (its work folders of the last regression have to exist)
free       the firmware as it is, run through its counters for real, and two controls. Streams of random samples that repeat after a prime number of hops
long       the firmware as it is, past 2^32 samples
rehearsal  sim, and the first hops of every job of free and long, for the RTL in Verilator (rehearse.sh)
"""
import hashlib
import json
import math
import multiprocessing
import os
import re
import shutil
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(os.path.dirname(HERE))
SOC = os.path.join(V2, "verify", "soc")
sys.path.insert(0, SOC)
import fw2_long  # noqa: E402
import run_soc  # noqa: E402
import wrap32  # noqa: E402

FW = os.path.join(V2, "runtime", "fw2")
FG = "-DFAST_GAP"
TARGETS = {"k4": ("fv2-pynq-k4_75", os.path.join("fpga", "g8_board", "out", "K4_75", "K4_75")),
           "h2t": ("fv2-pynq-h2t-k4_62", os.path.join("fpga", "h2t_board", "out", "H2T5_K4_62_main", "H2T5_K4_62_main"))}
JOBS = {  # name: (session, model or shape of wrap32.py, hop, flags, change of the firmware, how far, first wrong hop or None)
    # how far: "2^32" samples | "period" of the counters t and fo | a number of hops
    "f9_default": ("free", "f9", 128, FG, None, 60000, None),
    "f9_before": ("free", "f9", 128, FG, "line", 60000, None),              # the line before ADR-0038, right this early: what the change costs in cycles
    "t24_period": ("free", "t24", 128, FG, None, "period", None),
    "s48_period": ("free", "s48", 192, FG, None, "period", None),
    "flat96_period": ("free", "flat96", 192, "", None, "period", None),
    "t24_plain_run": ("free", "t24", 128, "", None, 40000, None),
    "s48_plain_run": ("free", "s48", 192, "", None, 40000, None),
    "long_shape": ("free", "long", 960, FG, None, 120000, None),
    "long_trial": ("free", "long", 960, FG, "trial", 120000, "fw2_long"),   # control: the lines of the first trial, wrong from the hop that fw2_long.py found
    "kws1_2p32": ("long", "kws1", 1024, FG, None, "2^32", None),
}
EDGE = 100          # hops kept word for word on each side of every point where a counter goes back


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def firmware(change):
    text = open(os.path.join(FW, "fv2_main.c"), encoding="utf-8", newline="").read()
    if change == "line":
        old, new = "int n1 = (int)(t / FV2_S) + fo, n0 = n1 - FV2_ADV;", "int n0 = (int)((t - FV2_HOP) / FV2_S), n1 = (int)(t / FV2_S);"
        assert text.count(old) == 1
        return text.replace(old, new)
    text, n = re.subn(r"#if \(FV2_S & \(FV2_S - 1\)\) \|\| \(FV2_T & \(FV2_T - 1\)\)\r?\n.*\n#endif", lambda m: fw2_long.TRIAL, text)
    assert change == "trial" and n == 1
    return text


def shape(name):
    path, window, strides = wrap32.M[name]
    m = json.load(open(os.path.join(V2, *path.split("/")), encoding="utf-8"))
    if strides:
        m["arch"]["window"] = window
        for c, a, s in zip(m["convs"], m["arch"]["convs"], strides):
            c["s"] = a["s"] = s
    S = math.prod(c["s"] for c in m["convs"])
    return path, m, window, S, window // S


def to_bin(src, dst):
    np.array([int(l, 16) for l in open(src) if l.strip()], dtype="<u4").tofile(dst)


def prepare_only(argv, call, build_sh=None):
    """run_soc.py up to the images, in this process."""
    real, path = run_soc.main, run_soc.wslpath
    run_soc.main = lambda: (sys.argv.append("--prepare-only=1"), real())
    if build_sh:
        run_soc.wslpath = lambda p: path(build_sh if p.endswith("build.sh") else p)
    sys.argv = argv
    keep, sys.stdout = sys.stdout, open(os.devnull, "w")
    try:
        (call or run_soc.main)()
    except SystemExit as e:
        assert not e.code, e.code
    finally:
        sys.stdout, run_soc.main, run_soc.wslpath = keep, real, path


def sim_job(args):
    case, folder, fast = args
    w = os.path.join(SOC, f"work_wrap32_{case}")
    files = [os.path.join(w, f) for f in ("imem.hex", "dmem.hex", os.path.join("compiled", "scratch.hex"), "stream.hex")]
    log = open(os.path.join(w, "soc.log")).read()
    before = [sha(f) for f in files]
    prepare_only(["wrap32.py", case], wrap32.main)               # builds the images again and reads the result of the simulation
    assert [sha(f) for f in files] == before, f"{case}: these are not the images that were simulated"
    r = json.load(open(os.path.join(w, "result.json")))
    for f, kind in zip(files, ("imem", "dmem", "scratch", "stream")):
        to_bin(f, os.path.join(folder, f"{case}.{kind}.bin"))
    model = os.path.join(w, "model.json") if wrap32.M[wrap32.CASES[case][0]][2] else os.path.join(V2, *r["model"].split("/"))
    shutil.copy(model, os.path.join(folder, f"{case}.model.json"))
    rtl = re.findall(r"^OUT (\d+) ([0-9a-f]+)", log, re.M)
    np.array([(int(c) & 0xFFFFFFFF, int(v, 16)) for c, v in rtl], dtype="<u4").tofile(os.path.join(folder, f"{case}.rtl.bin"))
    K = len(json.load(open(model))["fc2"]["bias"])
    return dict(name=case, kind="sim", model=r["model"], window=r["window"], frames=r["frames"], total_stride=r["total_stride"], hop=r["hop"], K=K,
                hops=r["hops_requested"], block=r["hops_requested"], keep=[[0, r["hops_requested"]]], fw_flags=r["fw_flags"], firmware=f"wrap32.py: starts at {r['starts_at']}",
                expected=r["ended"], first_wrong=r["goes_back_in_hop"] if r["ended"] != "right" else None, goes_back_in=[r["goes_back_in_hop"]], max_s=20)


def free_job(args):
    name, folder, short = args
    _, model, hop, flags, change, far, wrong = JOBS[name]
    path, m, window, S, T = shape(model)
    mpath = os.path.join(folder, f"{name}.model.json")
    json.dump(m, open(mpath, "w"))
    adv, pow2 = hop // S, not (S & (S - 1) or T & (T - 1))
    # hops in which the counters go back: t passes 2^32, or 65,536 frames are taken out of t (from 131,072 frames on)
    first, step = (2 ** 32 // S, 2 ** 32 // S) if pow2 else (131072, 65536)
    hops = far if isinstance(far, int) else (first + 2 * T) // adv + 1000 if far == "2^32" else ((T + 2) * 65536 + 2 * T) // adv + 1000
    back = [f // adv - 1 + bool(f % adv) for f in range(first, hops * adv + 1, step)]
    if wrong:
        out = json.load(open(os.path.join(SOC, "work_fw2_long", "result.json")))["long_fast_trial"]["result"]
        wrong = int(re.match(r"wrong hop (\d+)", out).group(1))
    build = None
    if change:
        fw = os.path.join(folder, "build", f"fw2_{name}")
        shutil.copytree(FW, fw)
        open(os.path.join(fw, "fv2_main.c"), "w", encoding="utf-8", newline="").write(firmware(change))
        build = os.path.join(fw, "build.sh")
    here, run_soc.HERE = run_soc.HERE, os.path.join(folder, "build")
    os.makedirs(run_soc.HERE, exist_ok=True)
    prepare_only(["run_soc.py", name, mpath, str(hop), "random", "4", f"--fw-flags={flags}"], None, build)
    run_soc.HERE = here
    w = os.path.join(folder, "build", f"work_{name}")
    for f, kind in (("imem.hex", "imem"), ("dmem.hex", "dmem"), (os.path.join("compiled", "scratch.hex"), "scratch")):
        to_bin(os.path.join(w, f), os.path.join(folder, f"{name}.{kind}.bin"))
    image = b"".join(open(os.path.join(w, "compiled", f), "rb").read() for f in ("fw.imem.bin", "fw.data.bin"))
    period = 211 if model == "long" else 1009
    np.random.default_rng(20261223).integers(-60, 61, period * hop).astype(np.int8).tofile(os.path.join(folder, f"{name}.stream.bin"))
    if short:
        hops, back, wrong = min(short, hops), [], None
    keep = [[0, EDGE]] + [[max(h - EDGE, 0), h + EDGE] for h in back + ([wrong] if wrong else [])] + [[hops - EDGE, hops]]
    merged = []
    for a, b in sorted([a, min(b, hops)] for a, b in keep if a < hops):
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([max(a, 0), b])
    return dict(name=name, kind="free", model=path, window=window, frames=T, total_stride=S, hop=hop, K=len(m["fc2"]["bias"]), hops=hops, block=min(4096, hops),
                keep=merged, fw_flags=flags, firmware=f"changed: {change}" if change else "runtime/fw2 as it is", image_sha256_16=hashlib.sha256(image).hexdigest()[:16],
                period_hops=period, expected="fails" if wrong else "right", first_wrong=wrong, goes_back_in=back, max_s=7200)


def main():
    target, what, folder = sys.argv[1], sys.argv[2], os.path.abspath(sys.argv[3])
    os.makedirs(folder)
    tid, bit = TARGETS[target]
    man = json.load(open(os.path.join(V2, "contracts", f"{tid}.target.json"), encoding="utf-8"))
    work = [(sim_job, (c, folder, 0)) for c in wrap32.CASES] if what in ("sim", "rehearsal") else []
    work += [(free_job, (n, folder, 60 if what == "rehearsal" else 0)) for n, j in JOBS.items() if what in (j[0], "rehearsal")]
    assert not set(JOBS) & set(wrap32.CASES)                     # a job's name is also the name of its files
    with multiprocessing.Pool(8, maxtasksperchild=1) as pool:
        jobs = [r.get() for r in [pool.apply_async(f, (a,)) for f, a in work]]
    for j in jobs:
        j.update({k: f"{j['name']}.{k}.bin" for k in ("imem", "dmem", "scratch", "stream")})
    for ext in ("bit", "hwh"):
        shutil.copy(os.path.join(V2, bit + "." + ext), os.path.join(folder, "fv2." + ext))
    for f in ("board_host.py", "stream_host.c"):
        shutil.copy(os.path.join(HERE, f), folder)
    send = ["fv2.bit", "fv2.hwh", "board_host.py", "stream_host.c"] + [j[k] for j in jobs for k in ("imem", "dmem", "scratch", "stream")]
    b = man["board"]
    commit = subprocess.run(["git", "-C", V2, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    ses = dict(name=f"{target}_{what}", target=tid, commit=commit, fv2_main_sha256=sha(os.path.join(FW, "fv2_main.c")), bit="fv2.bit",
               fclk0_mhz=b["fclk0_mhz"], registers={k: int(str(v), 0) for k, v in b["expected_registers"].items() if k in ("ID", "CAND_ID", "PARAMS")},
               sha256={f: sha(os.path.join(folder, f)) for f in send}, jobs=jobs)
    assert ses["sha256"]["fv2.bit"] == b["bitstream"]["sha256"], "not the bitstream of the target manifest"
    json.dump(ses, open(os.path.join(folder, "session.json"), "w", newline="\n"), indent=1)
    shutil.rmtree(os.path.join(folder, "build"), ignore_errors=True)
    subprocess.run(["tar", "czf", os.path.basename(folder) + ".tar.gz", "session.json", *send], cwd=folder, check=True)
    print(ses["name"], len(jobs), "jobs,", sum(j["hops"] for j in jobs), "hops")


if __name__ == "__main__":
    main()
