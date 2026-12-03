"""G2: profile a firmware image on the unmodified 1.0 SoC RTL over the warm windows (1..N-1).

Hardware counters (fv2_perf, conservation-checked) give the CPU FSM state breakdown; a PC histogram mapped to ELF
symbols gives the per-function breakdown. Usage: python prof_fw.py <build_dir> <image_tag>
Writes <build_dir>/profile_<tag>.json. Evidence class: SIM (1.0 RTL).
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from run_fw import VIV, compile_sim, to_hex, wsl  # noqa: E402

STATES = ["FETCH", "DECODE", "ALU_EXEC", "ALU_WB", "ADDR_EXEC", "MEM_CHECK", "LOAD_WAIT", "LOAD_WB", "STORE_WAIT",
          "BR_EXEC", "BR_COMMIT", "JUMP_EXEC", "JUMP_COMMIT", "FENCE_COMMIT", "HALTED", "CUSTOM_START",
          "CUSTOM_WAIT", "CUSTOM_COMMIT", "CUSTOM_ACC_READ"]
EVENTS = ["retired", "imem_req", "dmem_req"]


def wslp(p):
    p = os.path.abspath(p).replace("\\", "/")
    return "/mnt/" + p[0].lower() + p[2:]


def main(build, tag):
    elf = os.path.join(build, f"{tag}.elf")
    syms = []
    for line in wsl(f"riscv64-unknown-elf-nm -n -S {wslp(elf)}").stdout.splitlines():
        parts = line.split()
        if len(parts) == 4 and parts[2] in "tTwW":
            syms.append((int(parts[0], 16), int(parts[1], 16), parts[3]))
    hdr = open(os.path.join(build, "model_fw.h")).read()
    nwin = int(re.search(r"#define N_WINDOWS (\d+)", hdr).group(1))
    nm = wsl(f"riscv64-unknown-elf-nm {wslp(elf)} | grep ' g_out$'").stdout
    gout = (int(nm.split()[0], 16) - 0x10000000) // 4
    ni = to_hex(os.path.join(build, f"{tag}.imem.bin"), os.path.join(build, f"{tag}.imem.hex"))
    to_hex(os.path.join(build, f"{tag}.dmem.bin"), os.path.join(build, f"{tag}.dmem.hex"))
    work = os.path.join(build, "xsim_prof")
    compile_sim(work, "tb_fw_prof")
    open(os.path.join(work, "fw_args.txt"), "w").write(f"../{tag}.imem.hex ../{tag}.dmem.hex {nwin} {gout} {ni}\n")
    log = os.path.abspath(os.path.join(build, f"prof_{tag}.log"))
    subprocess.run([os.path.join(VIV, "xsim.bat"), "tb_fw_prof", "-runall", "-log", log], cwd=work,
                   capture_output=True, text=True)
    txt = open(log).read()
    perf = {int(a): int(b) for a, b in re.findall(r"PERF (\d+) (\d+)", txt)}
    cons = re.search(r"PERF_CONS_ERR (\d+) PERF_OVF (\d+)", txt)
    pcs = [(int(a), int(b)) for a, b in re.findall(r"^PC (\d+) (\d+)", txt, re.M)]
    elapsed = perf[0]
    states = {STATES[i]: perf[1 + i] for i in range(19)}
    events = {EVENTS[i]: perf[20 + i] for i in range(3)}
    funcs = {}
    for pc, n in pcs:
        name = next((s[2] for s in syms if s[0] <= pc < s[0] + max(s[1], 4)), f"0x{pc:x}")
        funcs[name] = funcs.get(name, 0) + n
    res = dict(image=tag, warm_windows=nwin - 1, elapsed=elapsed, cycles_per_window=elapsed / (nwin - 1),
               conservation_ok=bool(cons and cons.group(1) == "0" and sum(states.values()) == elapsed),
               overflow=bool(cons and cons.group(2) != "0"), states=states,
               state_share={k: v / elapsed for k, v in states.items() if v},
               events=events, cpi=elapsed / max(events["retired"], 1), pc_cycles_total=sum(n for _, n in pcs),
               function_share={k: v / elapsed for k, v in sorted(funcs.items(), key=lambda kv: -kv[1])},
               evidence_class="SIM (1.0 SoC RTL + fv2_perf counters)")
    json.dump(res, open(os.path.join(build, f"profile_{tag}.json"), "w"), indent=1)
    print(json.dumps({k: res[k] for k in ["image", "cycles_per_window", "conservation_ok", "cpi", "pc_cycles_total",
                                          "elapsed"]}))
    print("states", {k: round(v, 3) for k, v in res["state_share"].items()})
    print("functions", {k: round(v, 3) for k, v in list(res["function_share"].items())[:12]})


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
