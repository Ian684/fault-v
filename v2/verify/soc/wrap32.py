"""The firmware's 32-bit sample counter (`t` in runtime/fw2/fv2_main.c) at the points where it goes back, on the RTL of the whole SoC (ADR-0038).

With a total stride and a number of frames that are powers of two, `t` just passes 2^32 samples (99 h at 12 kHz, 75 h at 16 kHz). For every other shape
the firmware takes 65536 frames out of `t` in time and keeps them in `fo`. The copies of the firmware built here start `t` at least one window before
such a point instead of at 0, at a frame for which the ring slots are those of a real run. The sequencer gets the counts since that start: it only
sees counts modulo 2^16, so it is told exactly what a real run would tell it, shifted by a constant.
Everything else is the unmodified firmware, compiler output and RTL; every hop is compared with the oracle (run_soc.py).
fw2_long.py covers the whole range of the counters without RTL.

  python wrap32.py <case>      cases: see CASES. Writes work_wrap32_<case>/result.json. Evidence class: SIM.
Exit code 0 when the case ends as CASES says:
  right   every hop right
  wrong   every hop before that point right, every hop from there on wrong, no error raised
  stop    every hop before that point right, then the sequencer reports an error and the firmware stops
"""
import json
import math
import os
import re
import shutil
import sys

import run_soc

HERE, V2 = run_soc.HERE, run_soc.V2
F9 = "models/cwru_pilot/fault9_v1/model_gap_s2.json"
KWS = "models/speech_pilot/kws10_v1/model_flat_s1.json"
M = {  # name: (model, window in samples, strides of the convolutions if changed)
    "f9": (F9, 1024, None), "pu3": ("models/paderborn/pu3_r1/model_gap_s3.json", 1024, None),
    "ecg": ("models/ptbxl/ecg5/model_gap_s2.json", 1024, None), "kwsq": ("models/speech_pilot/kws10_c_qat/model_gap_s2.json", 8192, None),
    "kws1": ("models/speech_pilot/kws10_v1/model_gap_s1.json", 8192, None), "flat": (KWS, 8192, None),
    # shapes that are not powers of two; no trained model has one
    "t24": (F9, 768, (4, 4, 2)),        # 24 frames
    "s48": (F9, 1536, (4, 4, 3)),       # total stride 48
    "long": (F9, 33600, (4, 4, 3)),     # both, 700 frames, a window above 32,768 samples
    "flat96": (KWS, 6144, (8, 4, 3))}   # total stride 96, flat head
FG = "-DFAST_GAP"
CASES = {  # name: (model, hop, hops, firmware flags, where, result)
    # where: "0" the start of the stream | "2^32" t passes 2^32 | "first" t goes back for the first time | "last" t goes back and so does fo
    "fast_from0": ("f9", 128, 24, FG, "0", "right"),
    "fast": ("f9", 128, 24, FG, "2^32", "right"),
    "fast_old": ("f9", 128, 24, FG, "2^32", "wrong"),            # control: the line before ADR-0038 put back
    "fast_hop512": ("f9", 512, 8, FG, "2^32", "right"),
    "fast_pu3": ("pu3", 256, 12, FG, "2^32", "right"),
    "fast_ecg32": ("ecg", 32, 68, FG, "2^32", "right"),
    "fast_ecg64": ("ecg", 64, 36, FG, "2^32", "right"),
    "fast_kwsq": ("kwsq", 256, 68, FG, "2^32", "right"),
    "fast_kws1": ("kws1", 256, 68, FG, "2^32", "right"),
    "plain": ("f9", 128, 24, "", "2^32", "right"),
    "flat": ("flat", 256, 40, "", "2^32", "right"),
    "t24_fast_from0": ("t24", 128, 40, FG, "0", "right"),
    "t24_fast": ("t24", 128, 40, FG, "first", "right"),
    "t24_fast_last": ("t24", 128, 40, FG, "last", "right"),
    "t24_fast_old": ("t24", 128, 40, FG, "2^32", "wrong"),       # control: without the lines for such shapes
    "t24_plain": ("t24", 128, 40, "", "first", "right"),
    "s48_fast_from0": ("s48", 192, 40, FG, "0", "right"),
    "s48_fast": ("s48", 192, 40, FG, "first", "right"),
    "s48_plain": ("s48", 192, 40, "", "first", "right"),
    "s48_plain_old": ("s48", 192, 40, "", "2^32", "stop"),       # control: without the lines for such shapes
    "long_fast": ("long", 960, 50, FG, "first", "right"),
    "long_fast_last": ("long", 960, 64, FG, "last", "right"),
    "flat96": ("flat96", 192, 40, "", "first", "right"),
}


def patched(text, start, fo, old):
    def sub(old, new):
        nonlocal text
        assert text.count(old) == 1, (old, text.count(old))
        text = text.replace(old, new)
    sub("u32 t = 0, s0 = 0, hop = 0;", f"const u32 T0 = {start}u; u32 t = T0, s0 = 0, hop = 0;")
    sub("int fo __attribute__((unused)) = 0;", f"int fo __attribute__((unused)) = {fo};")
    text, n = re.subn(r"cmd\(OP_RUN, (e|FV2_NCONV - 1), t / fv2_cums\[\1\]\)", r"cmd(OP_RUN, \1, t / fv2_cums[\1] - T0 / fv2_cums[\1])", text)
    assert n == 3, n
    sub("cmd(OP_RELEASE, FV2_RINGL, (u32)n1 - FV2_T + FV2_ADV);", "cmd(OP_RELEASE, FV2_RINGL, (u32)n1 - T0 / FV2_S - FV2_T + FV2_ADV);")
    sub("cmd(OP_RELEASE, FV2_RINGL, N - FV2_T + FV2_ADV);", "cmd(OP_RELEASE, FV2_RINGL, N - T0 / FV2_S - FV2_T + FV2_ADV);")
    if old == "fast_old":
        sub("int n1 = (int)(t / FV2_S) + fo, n0 = n1 - FV2_ADV;", "int n0 = (int)((t - FV2_HOP) / FV2_S), n1 = (int)(t / FV2_S);")
    elif old:
        text, n = re.subn(r"        if \(t >= 2u \* 65536u \* FV2_S\) .*\n", "", text)
        assert n == 1, n
    return text


def main():
    case = sys.argv[1]
    name, hop, hops, flags, where, expected = CASES[case]
    path, window, strides = M[name]
    mpath = os.path.join(V2, *path.split("/"))
    m = json.load(open(mpath, encoding="utf-8"))
    if strides:    # the averaging head does not depend on the number of frames, so the weights fit as they are
        m["arch"]["window"] = window
        for c, a, s in zip(m["convs"], m["arch"]["convs"], strides):
            c["s"] = a["s"] = s
    S = math.prod(c["s"] for c in m["convs"])
    T = window // S
    start = fo = 0
    end = 2 ** 32
    if where == "2^32":
        start = (end - window) // window * window
    elif where != "0":     # at 2 * 65536 frames; T - 1 times 65536 frames are already out of t in the "last" case
        end, fo = 2 * 65536 * S, 65536 * (T - 1) if where == "last" else 0
        start = S * next(n for n in range(2 * 65536 - T, 0, -1) if (n + fo) % T == 0)
    last = next(h for h in range(hops) if start + (h + 1) * hop >= end) if where != "0" else hops   # first hop after that point
    work = os.path.join(HERE, f"work_wrap32_{case}")
    fw = os.path.join(work, "fw2")
    os.makedirs(work, exist_ok=True)
    shutil.copytree(os.path.join(V2, "runtime", "fw2"), fw, dirs_exist_ok=True)
    src = os.path.join(fw, "fv2_main.c")
    text = open(os.path.join(V2, "runtime", "fw2", "fv2_main.c"), encoding="utf-8", newline="").read()
    open(src, "w", encoding="utf-8", newline="").write(patched(text, start, fo, case if case.endswith("_old") else None))
    if strides:
        mpath = os.path.join(work, "model.json")
        json.dump(m, open(mpath, "w"))
    real = run_soc.wslpath
    run_soc.wslpath = lambda p: real(os.path.join(fw, "build.sh") if p.endswith("build.sh") else p)
    sys.argv = ["run_soc.py", f"wrap32_{case}", mpath, str(hop), "random", str(hops), f"--fw-flags={flags}"]
    run_soc.main()
    out = os.path.join(work, "result.json")
    r = json.load(open(out))
    bad = [int(e.split()[1][:-1]) for e in r["errors"] if e.startswith("hop ")]
    n, stopped = r["hops_checked"], bool(r["seq_errors"] or r["halt"])
    ended = "right" if r["verdict"] == "PASS" else "wrong" if n == hops and not stopped and bad == list(range(last, hops)) else \
        "stop" if n == last and not bad and r["seq_errors"] else "other"
    r.update(model=path, window=window, frames=T, total_stride=S, where=where, starts_at=start, frames_out_of_t=fo, goes_back_in_hop=last if where != "0" else None,
             wrong_hops=bad, expected=expected, ended=ended)
    json.dump(r, open(out, "w"), indent=1)
    print(case, ended, "as expected," if ended == expected else f"NOT AS EXPECTED ({expected}),", r["hops_ok"], "of", n, "hops right, goes back in hop",
          last if where != "0" else None, "sequencer errors", r["seq_errors"][:1])
    sys.exit(ended != expected)


if __name__ == "__main__":
    main()
