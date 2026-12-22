"""The firmware's 32-bit sample counter (`t` in runtime/fw2/fv2_main.c) across 2^32 samples, on the RTL of the whole SoC.

2^32 samples of one stream take 99 h at 12 kHz and 75 h at 16 kHz. The copies of the firmware built here start `t` PRE hops before the wrap
instead of at 0 and give the sequencer the counts since the start. The sequencer only sees counts modulo 2^16, and 2^32 / stride is a multiple
of 2^16 for the power-of-two strides of every model here, so it is told exactly what it would be told after 2^32 - PRE*hop real samples.
Everything else is the unmodified firmware, compiler output and RTL; every hop is compared with the oracle (run_soc.py).

  python wrap32.py <case>      cases: see CASES. Writes work_wrap32_<case>/result.json. Evidence class: SIM.
"""
import json
import os
import re
import shutil
import sys

import run_soc

HERE, V2 = run_soc.HERE, run_soc.V2
F9, SP = "models/cwru_pilot/fault9_v1/model_gap_s2.json", "models/speech_pilot/kws10_v1/model_flat_s1.json"
PRE = 8   # hops before the wrap: a whole window of the fault model, so the ring positions are those of a real run
CASES = {  # name: (model, hop, hops, firmware flags, start before the wrap, with the proposed fix)
    "fast_from0": (F9, 128, 24, "-DFAST_GAP", False, False),
    "fast": (F9, 128, 24, "-DFAST_GAP", True, False),
    "fast_fixed": (F9, 128, 24, "-DFAST_GAP", True, True),
    "fast_fixed_from0": (F9, 128, 24, "-DFAST_GAP", False, True),
    "plain": (F9, 128, 24, "", True, False),
    "flat": (SP, 256, 12, "", True, False),
}


def patched(text, start, fix):
    def sub(old, new):
        nonlocal text
        assert text.count(old) == 1, (old, text.count(old))
        text = text.replace(old, new)
    sub("u32 t = 0, s0 = 0, hop = 0;", f"const u32 T0 = {start}u; u32 t = T0, s0 = 0, hop = 0;")
    text, n = re.subn(r"cmd\(OP_RUN, (e|FV2_NCONV - 1), t / fv2_cums", r"cmd(OP_RUN, \1, (t - T0) / fv2_cums", text)
    assert n == 3, n
    sub("cmd(OP_RELEASE, FV2_RINGL, (u32)n1 - FV2_T + FV2_ADV);", "cmd(OP_RELEASE, FV2_RINGL, (u32)n1 - T0 / FV2_S - FV2_T + FV2_ADV);")
    sub("cmd(OP_RELEASE, FV2_RINGL, N - FV2_T + FV2_ADV);", "cmd(OP_RELEASE, FV2_RINGL, N - T0 / FV2_S - FV2_T + FV2_ADV);")
    if fix:   # the hop is a whole number of frames (fv2c checks it), so the first new frame follows from the last one
        sub("int n0 = (int)((t - FV2_HOP) / FV2_S), n1 = (int)(t / FV2_S);", "int n1 = (int)(t / FV2_S), n0 = n1 - FV2_ADV;")
    return text


def main():
    case = sys.argv[1]
    model, hop, hops, flags, wrap, fix = CASES[case]
    work = os.path.join(HERE, f"work_wrap32_{case}")
    fw = os.path.join(work, "fw2")
    os.makedirs(work, exist_ok=True)
    shutil.copytree(os.path.join(V2, "runtime", "fw2"), fw, dirs_exist_ok=True)
    src = os.path.join(fw, "fv2_main.c")
    text = open(os.path.join(V2, "runtime", "fw2", "fv2_main.c"), encoding="utf-8", newline="").read()
    open(src, "w", encoding="utf-8", newline="").write(patched(text, 2 ** 32 - PRE * hop if wrap else 0, fix))
    real = run_soc.wslpath
    run_soc.wslpath = lambda p: real(os.path.join(fw, "build.sh") if p.endswith("build.sh") else p)
    sys.argv = ["run_soc.py", f"wrap32_{case}", os.path.join(V2, *model.split("/")), str(hop), "random", str(hops), f"--fw-flags={flags}"]
    run_soc.main()
    path = os.path.join(work, "result.json")
    r = json.load(open(path))
    bad = [int(e.split()[1][:-1]) for e in r["errors"] if e.startswith("hop ")]
    r.update(model=model, starts_at=2 ** 32 - PRE * hop if wrap else 0, wrap_in_hop=PRE - 1 if wrap else None, proposed_fix=fix, wrong_hops=bad)
    json.dump(r, open(path, "w"), indent=1)
    print(case, r["verdict"], "wrong hops", bad, "of", r["hops_checked"], "sequencer errors", len(r["seq_errors"]))


if __name__ == "__main__":
    main()
