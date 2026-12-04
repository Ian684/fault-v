"""Run firmware images on the unmodified Fault-V 1.0 SoC RTL (Vivado xsim) and check classes against the oracle.

Usage: python run_fw.py <build_dir> <model.json> <stream.npy> [MODE_STREAM MODE_DENSE]
Writes <build_dir>/result_<mode>.json with per-window cycles, retired instructions and class agreement.
Evidence class: SIM (cycle-accurate RTL of the 1.0 SoC with behavioural SRAM models), not board.
"""
import json
import os
import re
import subprocess
import sys

import numpy as np

V2 = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REPO = os.path.dirname(V2)
sys.path.insert(0, os.path.join(V2, "reference"))
from oracle import Oracle  # noqa: E402

VIV = r"D:\Xilinx\Vivado\2022.2\bin"
RTL = os.environ.get("FAULTV2_RTL", os.path.join(REPO, "final", "design", "rtl"))


def wsl(cmd):
    return subprocess.run(["wsl", "-d", "Ubuntu-D", "--", "bash", "-c", cmd], capture_output=True, text=True)


def to_hex(binpath, hexpath):
    b = open(binpath, "rb").read()
    b += b"\0" * (-len(b) % 4)
    words = [int.from_bytes(b[i:i + 4], "little") for i in range(0, len(b), 4)]
    open(hexpath, "w").write("\n".join(f"{w:08x}" for w in words) + "\n")
    return len(words)


def compile_sim(work, tb="tb_fw"):
    os.makedirs(work, exist_ok=True)
    order = ["fault_v_pkg.sv", "a_stream_pkg.sv"]
    files = [os.path.join(RTL, f) for f in order] + sorted(
        os.path.join(RTL, f) for f in os.listdir(RTL) if f.endswith(".sv") and f not in order)
    files += [os.path.join(REPO, "final", "design", "macros", "model.v"), os.path.join(V2, "rtl", "perf", "fv2_perf.sv"),
              os.path.join(os.path.dirname(os.path.abspath(__file__)), tb + ".sv")]
    r = subprocess.run([os.path.join(VIV, "xvlog.bat"), "--sv"] + files, cwd=work, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("xvlog failed:\n" + r.stdout[-2000:])
    r = subprocess.run([os.path.join(VIV, "xelab.bat"), tb, "-s", tb, "--debug", "off"], cwd=work,
                       capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("xelab failed:\n" + r.stdout[-2000:])


def main(build, model_path, stream_npy, modes):
    hdr = open(os.path.join(build, "model_fw.h")).read()
    nwin = int(re.search(r"#define N_WINDOWS (\d+)", hdr).group(1))
    hop = int(re.search(r"#define HOP (\d+)", hdr).group(1))
    first = int(re.search(r"#define FIRST_END (\d+)", hdr).group(1))
    model = json.load(open(model_path))
    x = np.load(stream_npy).astype(np.int64)
    oracle = Oracle(model)
    expect = [oracle.window(x, first + w * hop)["cls"] for w in range(nwin)]
    work = os.path.join(build, "xsim")
    compile_sim(work)
    for mode in modes:
        elf = os.path.abspath(os.path.join(build, f"{mode}.elf"))
        nm = wsl(f"riscv64-unknown-elf-nm /mnt/{elf[0].lower()}{elf[2:].replace(os.sep, '/')} | grep ' g_out$'").stdout
        gout = (int(nm.split()[0], 16) - 0x10000000) // 4
        ni = to_hex(os.path.join(build, f"{mode}.imem.bin"), os.path.join(build, f"{mode}.imem.hex"))
        to_hex(os.path.join(build, f"{mode}.dmem.bin"), os.path.join(build, f"{mode}.dmem.hex"))
        log = os.path.abspath(os.path.join(build, f"xsim_{mode}.log"))
        open(os.path.join(work, "fw_args.txt"), "w").write(f"../{mode}.imem.hex ../{mode}.dmem.hex {nwin} {gout} {ni} {os.environ.get('FAULTV2_MAXCYC', '60000000')}\n")
        r = subprocess.run([os.path.join(VIV, "xsim.bat"), "tb_fw", "-runall", "-log", log], cwd=work,
                           capture_output=True, text=True)
        txt = open(log).read()
        wins = [tuple(map(int, m)) for m in re.findall(r"WIN (\d+) cycles=(\d+) at=(\d+) retired=(\d+)", txt)]
        outs = {int(a): int(b) for a, b in re.findall(r"OUT (\d+) (-?\d+)", txt)}
        halt = re.search(r"HALT cause=(\d+) status=(\d+) cycles=(\d+) retired=(\d+)", txt)
        got = [outs.get(w) for w in range(nwin)]
        cyc = [c for (_, c, _, _) in wins]
        steady = cyc[1:] if len(cyc) > 1 else cyc
        res = dict(mode=mode, model=os.path.basename(model_path), windows=nwin, hop=hop, halt_cause=int(halt.group(1)) if halt else None,
                   status=int(halt.group(2)) if halt else None, total_cycles=int(halt.group(3)) if halt else None,
                   retired=int(halt.group(4)) if halt else None, per_window_cycles=cyc,
                   steady_median_cycles=float(np.median(steady)) if steady else None,
                   class_agreement=sum(int(g == e) for g, e in zip(got, expect)), expected=expect, got=got,
                   verdict="PASS" if halt and int(halt.group(1)) == 9 and int(halt.group(2)) == 1 and got == expect
                   else "FAIL", evidence_class="SIM (1.0 SoC RTL, xsim)")
        json.dump(res, open(os.path.join(build, f"result_{mode}.json"), "w"), indent=1)
        print(json.dumps({k: res[k] for k in ["mode", "model", "verdict", "halt_cause", "class_agreement", "windows",
                                              "steady_median_cycles", "total_cycles", "retired"]}), flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:] or ["MODE_STREAM", "MODE_DENSE"])
