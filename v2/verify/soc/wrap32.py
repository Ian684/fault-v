"""The firmware's 32-bit sample counter (`t` in runtime/fw2/fv2_main.c) across 2^32 samples, on the RTL of the whole SoC (ADR-0038).

2^32 samples of one stream take 99 h at 12 kHz and 75 h at 16 kHz. The copies of the firmware built here start `t` at least one window before the
wrap instead of at 0, at a multiple of the window, so the ring slots are those of a real run. The sequencer gets the counts since that start: it only
sees counts modulo 2^16, so it is told exactly what a real run would tell it, shifted by a constant.
Everything else is the unmodified firmware, compiler output and RTL; every hop is compared with the oracle (run_soc.py).

  python wrap32.py <case>      cases: see CASES. Writes work_wrap32_<case>/result.json. Evidence class: SIM.
Exit code 0 when the case ends as CASES says:
  right   every hop right
  wrong   every hop before the wrap right, every hop from the wrap on wrong, no error raised
  stop    every hop before the wrap right, then the sequencer reports an error and the firmware stops
"""
import json
import os
import re
import shutil
import sys

import run_soc

HERE, V2 = run_soc.HERE, run_soc.V2
F9 = "models/cwru_pilot/fault9_v1/model_gap_s2.json"
M = {  # name: (model, window in samples, stride of the last convolution if changed)
    "f9": (F9, 1024, None), "pu3": ("models/paderborn/pu3_r1/model_gap_s3.json", 1024, None),
    "ecg": ("models/ptbxl/ecg5/model_gap_s2.json", 1024, None), "kwsq": ("models/speech_pilot/kws10_c_qat/model_gap_s2.json", 8192, None),
    "kws1": ("models/speech_pilot/kws10_v1/model_gap_s1.json", 8192, None),
    "flat": ("models/speech_pilot/kws10_v1/model_flat_s1.json", 8192, None),
    "t24": (F9, 768, None),    # window of 24 frames: not a power of two (no trained model has this shape)
    "s48": (F9, 1536, 3)}      # total stride 48: not a power of two (no trained model has this shape)
FG = "-DFAST_GAP"
CASES = {  # name: (model, hop, hops, firmware flags, start before the wrap, result)
    "fast_from0": ("f9", 128, 24, FG, False, "right"),
    "fast": ("f9", 128, 24, FG, True, "right"),
    "fast_old": ("f9", 128, 24, FG, True, "wrong"),      # negative control: the line before ADR-0038 put back
    "fast_hop512": ("f9", 512, 8, FG, True, "right"),
    "fast_pu3": ("pu3", 256, 12, FG, True, "right"),
    "fast_ecg32": ("ecg", 32, 68, FG, True, "right"),
    "fast_ecg64": ("ecg", 64, 36, FG, True, "right"),
    "fast_kwsq": ("kwsq", 256, 68, FG, True, "right"),
    "fast_kws1": ("kws1", 256, 68, FG, True, "right"),
    "plain": ("f9", 128, 24, "", True, "right"),
    "flat": ("flat", 256, 40, "", True, "right"),
    "t24_fast_from0": ("t24", 128, 40, FG, False, "right"),
    "t24_fast": ("t24", 128, 40, FG, True, "wrong"),     # known limit (ADR-0038)
    "t24_plain": ("t24", 128, 40, "", True, "right"),
    "s48_fast_from0": ("s48", 192, 40, FG, False, "right"),
    "s48_fast": ("s48", 192, 40, FG, True, "stop"),      # known limit (ADR-0038)
    "s48_plain": ("s48", 192, 40, "", True, "stop"),     # known limit (ADR-0038)
}


def patched(text, start, old_line):
    def sub(old, new):
        nonlocal text
        assert text.count(old) == 1, (old, text.count(old))
        text = text.replace(old, new)
    sub("u32 t = 0, s0 = 0, hop = 0;", f"const u32 T0 = {start}u; u32 t = T0, s0 = 0, hop = 0;")
    text, n = re.subn(r"cmd\(OP_RUN, (e|FV2_NCONV - 1), t / fv2_cums\[\1\]\)", r"cmd(OP_RUN, \1, t / fv2_cums[\1] - T0 / fv2_cums[\1])", text)
    assert n == 3, n
    sub("cmd(OP_RELEASE, FV2_RINGL, (u32)n1 - FV2_T + FV2_ADV);", "cmd(OP_RELEASE, FV2_RINGL, (u32)n1 - T0 / FV2_S - FV2_T + FV2_ADV);")
    sub("cmd(OP_RELEASE, FV2_RINGL, N - FV2_T + FV2_ADV);", "cmd(OP_RELEASE, FV2_RINGL, N - T0 / FV2_S - FV2_T + FV2_ADV);")
    if old_line:
        sub("int n1 = (int)(t / FV2_S), n0 = n1 - FV2_ADV;", "int n0 = (int)((t - FV2_HOP) / FV2_S), n1 = (int)(t / FV2_S);")
    return text


def main():
    case = sys.argv[1]
    name, hop, hops, flags, wrap, expected = CASES[case]
    path, window, stride = M[name]
    start = (2 ** 32 - window) // window * window if wrap else 0
    last = next(h for h in range(hops) if start + (h + 1) * hop >= 2 ** 32) if wrap else hops   # first hop after which t has wrapped
    work = os.path.join(HERE, f"work_wrap32_{case}")
    fw = os.path.join(work, "fw2")
    os.makedirs(work, exist_ok=True)
    shutil.copytree(os.path.join(V2, "runtime", "fw2"), fw, dirs_exist_ok=True)
    src = os.path.join(fw, "fv2_main.c")
    text = open(os.path.join(V2, "runtime", "fw2", "fv2_main.c"), encoding="utf-8", newline="").read()
    open(src, "w", encoding="utf-8", newline="").write(patched(text, start, case == "fast_old"))
    mpath = os.path.join(V2, *path.split("/"))
    if name in ("t24", "s48"):   # the averaging head does not depend on the number of frames, so the weights fit as they are
        m = json.load(open(mpath, encoding="utf-8"))
        m["arch"]["window"] = window
        if stride:
            m["convs"][-1]["s"] = m["arch"]["convs"][-1]["s"] = stride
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
    r.update(model=path, window=window, last_stride=stride, starts_at=start, wrap_in_hop=last if wrap else None, wrong_hops=bad,
             expected=expected, ended=ended)
    json.dump(r, open(out, "w"), indent=1)
    print(case, ended, "as expected," if ended == expected else f"NOT AS EXPECTED ({expected}),", r["hops_ok"], "of", n, "hops right, wrap in hop",
          last if wrap else None, "sequencer errors", r["seq_errors"][:1])
    sys.exit(ended != expected)


if __name__ == "__main__":
    main()
