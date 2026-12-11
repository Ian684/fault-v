"""G10 (ADR-0027): run the 1.0-platform baselines B0-B4 on one model/hop/stream and check class AND logits against the oracle.

  python run_v1.py <B0|B1|B2|B3|B4> <model.json> <hop> <stream.npy> <max_hops> <out.json> [--unit=] [--max-cycles=]
                   [--b2-l=L1,L2,LF]  (words; 0 = never use the accelerator)

Firmware: runtime/fw/fv2_fw_b1.c with -DG10_LOGITS -DMODE_STREAM (ADR-0018: one C source for all CPUs).
  B0: rv32i  -DPLAIN_C   on the unmodified 1.0 SoC (final/design/rtl), xsim
  B1: rv32i  (custom ISA) on the unmodified 1.0 SoC, xsim
  B2: rv32i  -DB2_ACCEL  on the unmodified 1.0 SoC: DOT jobs on the 1.0 accelerator above per-layer lengths, xsim
  B3: rv32i_zmmul -DPLAIN_C on rtl/v1_zmmul_p (the 2.0 host core in the 1.0 SoC), xsim
  B4: rv32im -DPLAIN_C on PicoRV32 (verify/b4_picorv32, iverilog), same link script (same memory sizes)
The stream is preloaded in DMEM (the 1.0 SoC has no streaming input): the largest number of hops <= max_hops that links
is used and recorded. Each run starts from reset. Evidence class SIM.
"""
import json
import os
import re
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(os.path.dirname(HERE))
REPO = os.path.dirname(V2)
FW = os.path.join(V2, "runtime", "fw")
sys.path.insert(0, os.path.join(V2, "reference"))
sys.path.insert(0, os.path.join(V2, "verify", "fw_v1"))
sys.path.insert(0, FW)
from oracle import Oracle  # noqa: E402
import run_fw  # noqa: E402
import gen_fw  # noqa: E402

CFG = {
    "B0": ("rv32i", "-DPLAIN_C", os.path.join(REPO, "final", "design", "rtl")),
    "B1": ("rv32i", "", os.path.join(REPO, "final", "design", "rtl")),
    "B2": ("rv32i", "-DB2_ACCEL", os.path.join(REPO, "final", "design", "rtl")),
    "B3": ("rv32i_zmmul", "-DPLAIN_C", os.path.join(V2, "rtl", "v1_zmmul_p")),
    "B4": ("rv32im", "-DPLAIN_C", None),
    "B5P": ("rv32im", "-DPLAIN_C", "cv32e40p:0"),                  # the B4 binary on CV32E40P (core-only comparison)
    "B5": ("rv32im", "-DPLAIN_C -DB5_XPULP", "cv32e40p:1"),         # + Xpulp SIMD dot product (cv.sdotsp.b)
}
CV = os.path.join(os.path.dirname(REPO), "external", "cv32e40p")   # tag cv32e40p_v1.8.3 (360d2728)


def cv_sim(work, pulp):
    """Compile tb_cv32e40p with xsim (COREV_PULP = pulp); returns the sim dir."""
    sim = os.path.join(work, "xsim_cv")
    os.makedirs(sim, exist_ok=True)
    rtl = os.path.join(CV, "rtl")
    fl = [l.strip().replace("${DESIGN_RTL_DIR}", rtl) for l in open(os.path.join(CV, "cv32e40p_manifest.flist"))]
    inc = [f"--include={l[len('+incdir+'):]}" for l in fl if l.startswith("+incdir+")]
    src = [l for l in fl if l.endswith(".sv") and "tb_wrapper" not in l and "tracer" not in l]
    top = os.path.join(sim, "tb_cv_top.sv")                         # the .bat wrappers split arguments on '='
    open(top, "w").write(f"module tb_cv_top; tb_cv32e40p #(.COREV_PULP({int(pulp)})) t(); endmodule\n")
    src += [os.path.join(V2, "verify", "b5_cv32e40p", "tb_cv32e40p.sv"), top]
    for tool, a in (("xvlog.bat", ["--sv"] + inc + src),
                    ("xelab.bat", ["tb_cv_top", "-s", "tb_cv", "--debug", "off", "--timescale", "1ns/1ps"])):
        r = subprocess.run([os.path.join(run_fw.VIV, tool)] + a, cwd=sim, capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(tool + " failed:\n" + r.stdout[-3000:])
    return sim


def wslp(p):
    p = os.path.abspath(p).replace("\\", "/")
    return "/mnt/" + p[0].lower() + p[2:]


def wsl(cmd):
    return subprocess.run(["wsl", "-d", "Ubuntu-D", "--", "bash", "-c", cmd], capture_output=True,
                          encoding="utf-8", errors="replace")  # cp950 default broke on a non-UTF-8 byte (G10 B4 record, 2026-12-11)


def build(work, model_path, spath, hop, n, march, flags):
    """gen_fw for n windows, then compile+link; returns (ok, log)."""
    gen_fw.main(model_path, spath, n, hop, os.path.join(work, "model_fw.h"), os.path.join(work, "x_stream.c"))
    gen_fw.emit_b1(json.load(open(model_path)), os.path.join(work, "model_b1.h"))
    w = wslp(work)
    cmd = (f"cd {w} && riscv64-unknown-elf-gcc -march={march} -mabi=ilp32 -O2 -Wall -Werror -ffreestanding -nostdlib "
           f"-nostartfiles -fno-builtin -DMODE_STREAM -DG10_LOGITS {flags} -I{w} -T {wslp(FW)}/link.ld "
           f"{wslp(FW)}/crt0.S {wslp(FW)}/fv2_fw_b1.c {w}/x_stream.c -lgcc -o fw.elf && "
           "riscv64-unknown-elf-objcopy -O binary -j .text fw.elf fw.imem.bin && "
           "riscv64-unknown-elf-objcopy -O binary -j .data fw.elf fw.dmem.bin && riscv64-unknown-elf-size fw.elf && "
           "riscv64-unknown-elf-nm fw.elf | grep ' g_out$'")
    r = wsl(cmd)
    return r.returncode == 0, r.stdout + r.stderr


def main():
    cfg, mpath, hop, spath, nmax, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4], int(sys.argv[5]), sys.argv[6]
    opt = {a.split("=", 1)[0][2:]: a.split("=", 1)[1] for a in sys.argv[7:] if "=" in a}
    march, flags, rtl = CFG[cfg]
    if cfg == "B2":
        L = opt.get("b2-l", "0,0,0").split(",")
        flags += " " + " ".join(f"-DB2_L{i}={v}" for i, v in zip(("1", "2", "F"), L))
    model = json.load(open(mpath))
    name = f"v1_{cfg}_{os.path.splitext(os.path.basename(mpath))[0]}_{hop}_{opt.get('unit', 'u')}"
    work = os.path.join(HERE, "work", name)
    os.makedirs(work, exist_ok=True)
    lo, hi, best, log = 1, nmax, None, ""
    while lo <= hi:                                                  # largest n that links (the stream lives in DMEM)
        mid = (lo + hi) // 2
        ok, lg = build(work, mpath, spath, hop, mid, march, flags)
        if ok:
            best, lo = mid, mid + 1
        else:
            log, hi = lg, mid - 1
    rec = dict(config=cfg, model=os.path.basename(mpath), hop=hop, unit=opt.get("unit"), march=march, fw_flags=flags,
               rtl=(rtl if rtl.startswith("cv32e40p") else os.path.relpath(rtl, REPO)) if rtl else "picorv32", evidence_class="SIM")
    if best is None:
        rec.update(status="REJECTED_CAPACITY", log=log[-1500:])
        json.dump(rec, open(out, "w"), indent=1); print(json.dumps(rec)[:400]); return
    ok, lg = build(work, mpath, spath, hop, best, march, flags)
    gout = (int(lg.strip().splitlines()[-1].split()[0], 16) - 0x10000000) // 4
    hdr = open(os.path.join(work, "model_fw.h")).read()
    first = int(re.search(r"#define FIRST_END (\d+)", hdr).group(1))
    K = int(re.search(r"#define NCLS (\d+)", hdr).group(1))
    nw = best * (K + 1)
    run_fw.to_hex(os.path.join(work, "fw.imem.bin"), os.path.join(work, "fw.imem.hex"))
    ni = run_fw.to_hex(os.path.join(work, "fw.imem.bin"), os.path.join(work, "fw.imem.hex"))
    run_fw.to_hex(os.path.join(work, "fw.dmem.bin"), os.path.join(work, "fw.dmem.hex"))
    maxc = int(opt.get("max-cycles", 200_000_000))
    if rtl and rtl.startswith("cv32e40p"):
        sim = cv_sim(work, rtl.split(":")[1])
        open(os.path.join(sim, "cv_args.txt"), "w").write(f"../fw.imem.hex ../fw.dmem.hex {nw} {gout} {maxc}\n")
        log = os.path.join(work, "xsim_cv.log")
        subprocess.run([os.path.join(run_fw.VIV, "xsim.bat"), "tb_cv", "-runall", "-log", log], cwd=sim, capture_output=True)
        txt = open(log).read()
        halt = re.search(r"HALT done=(\d+) status=(\d+) cycles=(\d+) bad_access=(\d+)", txt)
        halted = bool(halt and int(halt.group(1)) == 1 and int(halt.group(2)) == 1 and int(halt.group(4)) == 0)
    elif cfg == "B4":
        b4 = os.path.join(V2, "verify", "b4_picorv32")
        open(os.path.join(b4, "pico_args.txt"), "w").write(
            f"{wslp(os.path.join(work, 'fw.imem.hex'))} {wslp(os.path.join(work, 'fw.dmem.hex'))} {nw} {gout}\n")
        txt = wsl(f"cd {wslp(b4)} && vvp -n tb_pico.vvp").stdout
        halt = re.search(r"HALT trap=(\d+) status=(\d+) cycles=(\d+) bad_access=(\d+)", txt)
        halted = bool(halt and int(halt.group(1)) == 1 and int(halt.group(2)) == 1 and int(halt.group(4)) == 0)
    else:
        run_fw.RTL = rtl
        sim = os.path.join(work, "xsim")
        run_fw.compile_sim(sim)
        open(os.path.join(sim, "fw_args.txt"), "w").write(f"../fw.imem.hex ../fw.dmem.hex {nw} {gout} {ni} {maxc}\n")
        log = os.path.join(work, "xsim.log")
        subprocess.run([os.path.join(run_fw.VIV, "xsim.bat"), "tb_fw", "-runall", "-log", log], cwd=sim, capture_output=True)
        txt = open(log).read()
        halt = re.search(r"HALT cause=(\d+) status=(\d+) cycles=(\d+) retired=(\d+)", txt)
        halted = bool(halt and int(halt.group(1)) == 9 and int(halt.group(2)) == 1)
    open(os.path.join(work, "sim.log"), "w").write(txt)
    wins = [int(c) for _, c in re.findall(r"WIN (\d+) cycles=(\d+)", txt)]
    outs = {int(a): int(b) for a, b in re.findall(r"OUT (\d+) (-?\d+)", txt)}
    x = np.load(spath).astype(np.int64)
    oracle = Oracle(model)
    hops = []
    for w in range(best):
        ref = oracle.window(x, first + w * hop)
        cls = outs.get(w * (K + 1))
        lg = [outs.get(w * (K + 1) + 1 + k) for k in range(K)]
        hops.append(dict(hop=w, cycles=wins[w] if w < len(wins) else None, cls=cls, ref_cls=int(ref["cls"]),
                         ok=bool(halted and cls == ref["cls"] and lg == [int(z) for z in ref["logits"]])))
    warm = [hh["cycles"] for hh in hops[3:] if hh["cycles"] is not None]
    slope = float(np.polyfit(range(len(warm)), warm, 1)[0]) if len(warm) > 2 else None
    rec.update(status="OK" if halted and all(hh["ok"] for hh in hops) else ("TIMEOUT" if "TIMEOUT" in txt else "MISMATCH"),
               hops_checked=len(hops), hops_ok=sum(hh["ok"] for hh in hops), first_end=first,
               l3_med=float(np.median(warm)) if warm else None, l3_slope_per_hop=slope, hops=hops,
               total_cycles=int(halt.group(3)) if halt else None, work=os.path.relpath(work, REPO))
    json.dump(rec, open(out, "w"), indent=1)
    print(json.dumps({k: rec[k] for k in ("config", "status", "hops_checked", "hops_ok", "l3_med", "l3_slope_per_hop")}))


if __name__ == "__main__":
    main()
