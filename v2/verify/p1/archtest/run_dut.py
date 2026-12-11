"""P1: run the riscv-arch-test images built by build.sh on the H2 RTL (fault_v_soc of asic/h2/sources.txt) in Vivado
xsim and compare each signature with Spike's.   python run_dut.py <build dir copied from WSL> <out dir> [mutant alu.sv] [test,test]
H2 is RV32I + Zmmul: DIV/DIVU/REM/REMU must halt with ILLEGAL (cause 1) and are reported as EXPECTED_ILLEGAL."""
import json, os, re, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); V2 = os.path.dirname(os.path.dirname(os.path.dirname(HERE))); REPO = os.path.dirname(V2)
VIV = r"D:\Xilinx\Vivado\2022.2\bin"
src, out = map(os.path.abspath, sys.argv[1:3]); MUT = sys.argv[3] if len(sys.argv) > 3 else None; ONLY = sys.argv[4].split(",") if len(sys.argv) > 4 else None; work = os.path.join(out, "xsim"); os.makedirs(work, exist_ok=True)
files = [os.path.join(V2, l.strip()) for l in open(os.path.join(V2, "asic/h2/sources.txt")) if l.strip() and "asic_top" not in l]
files = [os.path.abspath(MUT) if MUT and os.path.basename(f) == "alu.sv" else f for f in files]  # negative control: mutant ALU
files += [os.path.join(REPO, "final/design/macros/model.v"), os.path.join(HERE, "tb_act.sv")]
for cmd in ([os.path.join(VIV, "xvlog.bat"), "--sv"] + files, [os.path.join(VIV, "xelab.bat"), "tb_act", "-s", "tb_act", "--debug", "off"]):
    r = subprocess.run(cmd, cwd=work, capture_output=True, text=True)
    if r.returncode: raise SystemExit("build failed:\n" + r.stdout[-3000:])
res = {}
for suite in ("I", "M"):
    for t in sorted(os.listdir(os.path.join(src, suite))):
        if ONLY and t not in ONLY: continue
        d = os.path.join(src, suite, t)
        if not os.path.exists(os.path.join(d, "imem.hex")):
            res[f"{suite}/{t}"] = {"result": "NOT_RUN", "why": "image exceeds the 16 KiB IMEM (link failed)"}; continue
        ni, nd = open(os.path.join(d, "sizes")).read().split(); lo, hi = open(os.path.join(d, "sig.range")).read().split()
        for f in ("imem.hex", "dmem.hex"): shutil.copy(os.path.join(d, f), os.path.join(work, f))
        open(os.path.join(work, "act_args.txt"), "w").write(f"imem.hex {ni} dmem.hex {nd} {lo} {hi}\n")
        log = os.path.join(d, "dut.log")
        subprocess.run([os.path.join(VIV, "xsim.bat"), "tb_act", "-runall", "-log", log], cwd=work, capture_output=True)
        txt = open(log).read(); h = re.search(r"^HALT (\d+) (\w+) (\w+)", txt, re.M)
        dut = re.findall(r"^S ([0-9a-fx]+)", txt, re.M); ref = open(os.path.join(d, "spike.sig")).read().split()
        cause = int(h.group(1)) if h else None
        if t.startswith(("div", "rem")):
            ok = cause == 1; r_ = "EXPECTED_ILLEGAL" if ok else "FAIL"
        else:
            ok = cause == 9 and dut == ref; r_ = "PASS" if ok else "FAIL"
        diff = [i for i, (a, b) in enumerate(zip(dut, ref)) if a != b]
        res[f"{suite}/{t}"] = {"result": r_, "halt_cause": cause, "fault_pc": h and h.group(2), "words": len(ref),
                               "dut_words": len(dut), "first_diff": diff[:3], "timeout": "TIMEOUT" in txt}
        print(suite, t, r_, cause, len(ref), diff[:3], flush=True)
json.dump(res, open(os.path.join(out, "results.json"), "w"), indent=1)
c = {}; [c.__setitem__(v["result"], c.get(v["result"], 0) + 1) for v in res.values()]; print(c)
