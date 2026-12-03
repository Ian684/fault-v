"""B4: run rv32im firmware (same C source as the 1.0 B0 baseline) on PicoRV32 (iverilog, WSL), check classes vs oracle.

Usage: python run_b4.py <build_dir/rv32im> <model.json> <stream.npy> MODE_STREAM [MODE_DENSE]
Evidence class: SIM (PicoRV32 RTL, ideal 1-cycle memory). Writes <build>/result_b4_<mode>.json.
"""
import json
import os
import re
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(V2, "reference"))
sys.path.insert(0, os.path.join(V2, "verify", "fw_v1"))
from oracle import Oracle  # noqa: E402
from run_fw import to_hex  # noqa: E402


def wslp(p):
    p = os.path.abspath(p).replace("\\", "/")
    return "/mnt/" + p[0].lower() + p[2:]


def main(build, model_path, stream_npy, modes):
    hdr = open(os.path.join(build, "model_fw.h")).read()
    nwin = int(re.search(r"#define N_WINDOWS (\d+)", hdr).group(1))
    hop = int(re.search(r"#define HOP (\d+)", hdr).group(1))
    first = int(re.search(r"#define FIRST_END (\d+)", hdr).group(1))
    model = json.load(open(model_path))
    x = np.load(stream_npy).astype(np.int64)
    oracle = Oracle(model)
    expect = [oracle.window(x, first + w * hop)["cls"] for w in range(nwin)]
    for mode in modes:
        tag = mode if mode.startswith("fv2_") else f"fv2_fw_{mode}"
        elf = os.path.join(build, f"{tag}.elf")
        nm = subprocess.run(["wsl", "-d", "Ubuntu-D", "--", "bash", "-c",
                             f"riscv64-unknown-elf-nm {wslp(elf)} | grep ' g_out$'"], capture_output=True, text=True).stdout
        gout = (int(nm.split()[0], 16) - 0x10000000) // 4
        to_hex(os.path.join(build, f"{tag}.imem.bin"), os.path.join(build, f"{tag}.imem.hex"))
        to_hex(os.path.join(build, f"{tag}.dmem.bin"), os.path.join(build, f"{tag}.dmem.hex"))
        open(os.path.join(HERE, "pico_args.txt"), "w").write(
            f"{wslp(os.path.join(build, tag + '.imem.hex'))} {wslp(os.path.join(build, tag + '.dmem.hex'))} {nwin} {gout}\n")
        r = subprocess.run(["wsl", "-d", "Ubuntu-D", "--", "bash", "-c", f"cd {wslp(HERE)} && vvp -n tb_pico.vvp"],
                           capture_output=True, text=True)
        txt = r.stdout
        log = os.path.join(build, f"b4_{mode}.log")
        open(log, "w").write(txt)
        wins = [int(c) for _, c in re.findall(r"WIN (\d+) cycles=(\d+)", txt)]
        outs = {int(a): int(b) for a, b in re.findall(r"OUT (\d+) (-?\d+)", txt)}
        halt = re.search(r"HALT trap=(\d+) status=(\d+) cycles=(\d+) bad_access=(\d+)", txt)
        got = [outs.get(w) for w in range(nwin)]
        res = dict(core="PicoRV32 ef203c2b (FAST_MUL, DIV, BARREL_SHIFTER, dual-port RF), rv32im -O2", mode=mode,
                   model=os.path.basename(model_path), hop=hop, windows=nwin, per_window_cycles=wins,
                   steady_median_cycles=float(np.median(wins[1:])) if len(wins) > 1 else None,
                   total_cycles=int(halt.group(3)) if halt else None, bad_access=int(halt.group(4)) if halt else None,
                   class_agreement=sum(int(g == e) for g, e in zip(got, expect)), got=got, expected=expect,
                   verdict="PASS" if halt and int(halt.group(1)) == 1 and int(halt.group(2)) == 1 and got == expect
                   and int(halt.group(4)) == 0 else "FAIL", evidence_class="SIM (PicoRV32 RTL, iverilog, 1-cycle memory)")
        json.dump(res, open(os.path.join(build, f"result_b4_{mode}.json"), "w"), indent=1)
        print(json.dumps({k: res[k] for k in ["mode", "model", "verdict", "class_agreement", "steady_median_cycles",
                                              "total_cycles", "bad_access"]}), flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:])
