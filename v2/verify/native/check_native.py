"""E09: native C reference (full recompute + streaming) vs the independent Python oracle, bit-exact on logits/class.

For each model: build test_host in WSL (gcc -O2 -Wall -Werror), feed a real tune stream, compare every window.
Also cross-compiles fv2_ref.c for rv32i and rv32im (-O2) to record code/data size (no execution here).
Usage: python check_native.py model.json [...]
"""
import json
import os
import subprocess
import sys
import tempfile

import numpy as np

V2 = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(V2, "reference"), os.path.join(V2, "models", "cwru_pilot")]
from oracle import Oracle  # noqa: E402

CDIR = os.path.join(V2, "runtime", "c")


def wsl_path(p):
    p = os.path.abspath(p).replace("\\", "/")
    return "/mnt/" + p[0].lower() + p[2:]


def wsl(cmd):
    r = subprocess.run(["wsl", "-d", "Ubuntu-D", "--", "bash", "-c", cmd], capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


def stream_for(model):
    if model["arch"].get("dataset") == "speech":
        import importlib.util
        spec = importlib.util.spec_from_file_location("sd", os.path.join(V2, "models", "speech_pilot", "data.py"))
        sd = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sd)
        s = sd.streams("tune", max_speakers=3)[1]
        return sd.quantize_signal(s["signal"][: 6 * sd.CLIP], model["input_scale"])
    if model["arch"].get("dataset") == "paderborn":
        import importlib.util
        spec = importlib.util.spec_from_file_location("pu", os.path.join(V2, "models", "paderborn", "data.py"))
        pu = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pu)
        r = pu.recordings("tune")[100]
        return pu.quantize_signal(r["signal"][:20000], model["input_scale"])
    import data as cd
    r = cd.recordings("tune", model["arch"]["classset"])[2]
    return cd.quantize_signal(r["signal"][:20000], model["input_scale"])


def main(paths):
    allok = True
    for p in paths:
        model = json.load(open(p))
        W = model["arch"]["window"]
        S = int(np.prod([c["s"] for c in model["convs"]]))
        hop = 4 * S
        x = stream_for(model)
        ends = list(range(W - 1, len(x), hop))
        with tempfile.TemporaryDirectory(dir=os.path.join(V2, "verify", "native")) as td:
            subprocess.run([sys.executable, os.path.join(CDIR, "gen_model_c.py"), p, os.path.join(td, "model.c")],
                           check=True, capture_output=True)
            x.astype(np.int8).tofile(os.path.join(td, "stream.bin"))
            open(os.path.join(td, "ends.txt"), "w").write("\n".join(map(str, ends)))
            c, t = wsl_path(CDIR), wsl_path(td)
            rc, so, se = wsl(f"cd {t} && gcc -O2 -Wall -Werror -I{c} {c}/fv2_ref.c {c}/test_host.c model.c -o th "
                             f"&& ./th stream.bin ends.txt")
            if rc:
                print(json.dumps(dict(model=p, build_or_run_error=se[-800:])))
                allok = False
                continue
            sizes = {}
            for arch in ("rv32i", "rv32im"):
                rc2, so2, se2 = wsl(f"cd {t} && riscv64-unknown-elf-gcc -march={arch} -mabi=ilp32 -O2 -Wall -Werror "
                                    f"-I{c} -c {c}/fv2_ref.c -o r.o && riscv64-unknown-elf-gcc -march={arch} "
                                    f"-mabi=ilp32 -O2 -I{c} -c model.c -o m.o && riscv64-unknown-elf-size r.o m.o")
                sizes[arch] = so2.strip().splitlines()[-2:] if rc2 == 0 else ("ERROR " + se2[-300:])
        oracle = Oracle(model)
        n = bad = 0
        bad_rc = 0
        for line, t_end in zip(so.strip().splitlines(), ends):
            parts = line.split("|")
            a = parts[0].split()
            cf, cs = int(a[1]), int(a[2])
            lf = list(map(int, a[4:]))
            lsv = list(map(int, parts[1].split()))
            o = oracle.window(x.astype(np.int64), t_end)
            n += 1
            if cs < 0:
                bad_rc += 1
            if not (cf == cs == o["cls"] and lf == o["logits"] and lsv == o["logits"]):
                bad += 1
        ok = bad == 0 and bad_rc == 0 and n == len(ends)
        allok &= ok
        print(json.dumps(dict(model=p.replace("\\", "/").split("v2/")[-1], windows=n, mismatches=bad,
                              stream_errors=bad_rc, rv32_size_text_data_bss=sizes,
                              verdict="PASS" if ok else "FAIL")), flush=True)
    print("ALL", "PASS" if allok else "FAIL")


if __name__ == "__main__":
    main(sys.argv[1:])
