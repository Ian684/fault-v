"""Paired xsim runs. From repo root: ../venv/Scripts/python.exe -B v2/verify/h2t/run.py soc|cert|directed"""
import hashlib
import os
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

HERE = Path(__file__).resolve().parent
V2 = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "soc"))
import run_soc

MODEL = V2 / "models/speech_pilot/kws10_c/model_flat_s1.json"
STREAM = V2.parents[1] / "data/derived/speech_tune_stream.npy"
PARAMS = "--rtl-params=SEQ_CERT:1,SEQ_CSCHEME:1"
H2 = list(map(Path, run_soc.rtl_files()))
REPLACE = {V2 / "rtl" / f for f in ("soc/fv2_soc.sv", "soc/fv2_mmio.sv", "state/fv2_seq.sv")}


REPLACE.update(V2 / "rtl/v1_zmmul_p" / f for f in ("control_fsm.sv", "fault_v_cpu.sv", "fault_v_io.sv"))


def sources(target):
    files = [V2 / "rtl/h2t" / p.name if target == "h2t" and p in REPLACE else p for p in H2]
    if target == "h2t":
        files[2:2] = [V2 / "rtl/h2t" / f for f in ("h2t_csr.sv", "h2t_clint.sv", "h2t_plic.sv", "h2t_div.sv", "h2t_pmp.sv")]
    return files


def receipt(mode, extra=(), stage="h2t2"):
    stage = os.environ.get("H2T_STAGE") or stage   # regress_h2t3.ps1 names every receipt h2t3_*
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    root = V2 / "evidence/runs" / f"{stage}_{mode}_{stamp}_{uuid4().hex[:6]}"
    root.mkdir(parents=True)
    print(root, flush=True)
    inputs = set(H2 + sources("h2t") + [Path(__file__), Path(run_soc.__file__)])
    inputs.update(p for p in HERE.iterdir() if p.is_file())
    inputs.update(extra)
    if mode in ("arch", "isa", "fw"):
        directory = {"arch": "p1/archtest", "isa": "isa", "fw": "fw_v1"}[mode]
        inputs.update(p for p in (HERE.parent / directory).iterdir() if p.is_file())
        inputs.add(V2 / "reference/iss_rv32.py")
    if mode == "fw":
        inputs.update(p for p in (V2 / "runtime/fw").iterdir() if p.is_file())
        inputs.update([V2 / "reference/oracle.py", V2 / "rtl/perf/fv2_perf.sv",
                       V2 / "models/cwru_pilot/fault9_v1/model_flat_s2.json",
                       V2 / "models/cwru_pilot/fault9_v1/model_gap_s2.json", STREAM.with_name("f9_tune_stream.npy")])
    if mode in ("formal", "csr"):
        inputs.update(p for p in (HERE.parent / "rvfi").iterdir() if p.is_file())
    if mode in ("soc", "cert", "jobs"):
        inputs.update([MODEL, STREAM, V2 / "tools/fv2c.py", V2 / "reference/oracle.py"])
        inputs.update(p for p in (V2 / "runtime/fw2").iterdir() if p.is_file())
        if mode == "cert":
            inputs.update(V2 / "benchmarks/g10" / f for f in ("run_g10.py", "fv2c_cert1.py"))
    else:
        inputs.add(HERE / "tb_h2t.sv")
    if mode in ("core", "trace", "core2"):
        inputs.update(HERE.parent / "isa" / f for f in ("isa_diff.py", "directed.py"))
        if mode == "trace":
            inputs.add(Path(sys.argv[1]))
    meta = dict(evidence="BMC" if mode in ("formal", "csr") else "SIM", command=[sys.executable, *sys.argv],
                commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
                dirty=subprocess.check_output(["git", "status", "--porcelain"], text=True).splitlines(),
                sha256={str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(inputs)})
    (root / "meta.json").write_text(json.dumps(meta, indent=2))
    return root


def soc(root, target):
    # Keep run_soc's compile, firmware, testbench, oracle and verdict intact.
    run_soc.HERE = str(root)
    run_soc.rtl_files = lambda *args: list(map(str, sources(target)))
    sys.argv = ["run_soc.py", target, str(MODEL), "256", str(STREAM), "12", PARAMS]
    run_soc.main()
    work = root / ("work_" + target)
    result = json.loads((work / "result.json").read_text())
    words = re.findall(r"^OUT .*", (work / "soc.log").read_text(), re.M)
    print(target, result["end"], len(words), flush=True)
    if result["verdict"] != "PASS" or not result["end"] or result["halt"] or len(words) != 144:
        raise SystemExit("SoC regression failed")
    return words, result["end"]


def cert(root, target):
    # B9 uses run_soc --prepare-only and checks the stamped CERT protocol.
    sys.path.insert(0, str(V2 / "benchmarks/g10"))
    import run_g10
    run_soc.rtl_files = lambda: list(map(str, sources(target)))
    result = root / (target + ".json")
    unit = root.name + "_" + target
    sys.argv = ["run_g10.py", "B9", str(MODEL), "256", str(STREAM), "12", str(result),
                "--unit=" + unit, "--keep"]
    run_g10.main()
    rec = json.loads(result.read_text())
    work = Path(rec["work"])
    shutil.copyfile(work / "soc.log", root / (target + ".log"))
    words = re.findall(r"^(?:OUT|MACS|END) .*", (work / "soc.log").read_text(), re.M)
    print(target, sum(rec["certified"]), words[-1], flush=True)
    if rec["status"] != "OK" or not rec["exact"] or len(words) != 12 * 18 + 1:
        raise SystemExit("B9 regression failed")
    return words


def directed(root, target):
    work = root / target
    work.mkdir()
    files = sources(target)[:-1] + [HERE / "tb_h2t.sv"]
    for tool, args in [("xvlog", ["--sv", *files]), ("xelab", ["tb_h2t", "-s", "direct"]),
                       ("xsim", ["direct", "-runall"])]:
        with (work / (tool + ".txt")).open("w") as log:
            subprocess.run([Path(run_soc.VIV) / (tool + ".bat"), *args], cwd=work,
                           stdout=log, stderr=subprocess.STDOUT, check=True)
    txt = (work / "xsim.txt").read_text()
    rows = re.findall(r"^CASE (\d+) (PASS|FAIL)", txt, re.M)
    print(target, rows, flush=True)
    expected = "FAIL" if target == "h2" else "PASS"
    if sorted(rows) != sorted((str(n), expected) for n in [4, 5, 6, 7, 8, 10]) or "COMPLETE" not in txt or re.search(r"^(Fatal|ERROR)", txt, re.M):
        raise SystemExit("Unexpected directed results")


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode in ("formal", "csr"):
        if any(not re.fullmatch(r"\w+_ch0", a) for a in sys.argv[2:]):
            raise SystemExit("expected check names ending in _ch0")
        # FV_MUTANT (passed to WSL through WSLENV) selects a formal mutant; it names the receipt.
        mutant = os.environ.get("FV_MUTANT", "")
        root = receipt(mode, stage="h2t2" + (f"mut{mutant}" if mutant else ""))
        os.environ["WSLENV"] = ":".join(filter(None, [os.environ.get("WSLENV", ""), "FV_MUTANT"]))
        subprocess.run(["wsl", "-d", "Ubuntu-D", "--", "bash", run_soc.wslpath(HERE / "formal.sh"),
                        run_soc.wslpath(root), mode, *(a+".sby" for a in sys.argv[2:])], check=True)
        sys.exit()
    run = {"soc": soc, "cert": cert, "directed": directed}[mode]
    root = receipt(mode)
    if run(root, "h2") != run(root, "h2t"):
        raise SystemExit("H2 and H2T output words or counters differ")
    print("PASS", mode)
