"""Cycles of the 1.0 CNN on the 1.0 SoC and on the 2.0 SoC, same inputs and same outputs (spec section 11, row "original CNN").

  python run_cnn10.py [held-out windows, default 1000]

old  the unchanged 1.0 demo program, RTL and bench (tb_cnn.sv): RV32I, custom instructions, stream accelerator; its own counter runs
     from the first fetch of the inference code to the first fetch after it, input and output in data memory.
new  port_cnn10.py -> tools/fv2c.py -> runtime/fw2 (all unchanged) on the 2.0 SoC with the settings of the frozen benchmark's B10
     (CPU_REQ_REG = CPU_REQ_DEC = 1). L2 as in G10: from the stamp after the input words are in data memory to the class word.
     Every logit and class is compared with the 1.0 arithmetic.
Evidence class: SIM. Writes evidence/runs/cnn10_<utc>_<id>/.
"""
import hashlib
import json
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import numpy as np

HERE = Path(__file__).resolve().parent
V2, REPO = HERE.parents[1], HERE.parents[2]
DEMO = REPO / "demo/fault-v-cnn-demo-v1.0/cnn_build"
SOC = V2 / "verify/soc"
sys.dont_write_bytecode = True
sys.path.insert(0, str(SOC))
import run_soc  # noqa: E402

n = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
git = lambda *a: subprocess.run(["git", *a], cwd=REPO, capture_output=True, text=True, check=True).stdout.strip()
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
out = V2 / "evidence/runs" / f"cnn10_{stamp}_{uuid4().hex[:6]}"
out.mkdir()
meta = dict(run_id=out.name, timestamp_utc=stamp, commit=git("rev-parse", "HEAD"), dirty=git("status", "--short", "--untracked-files=no"),
            command=subprocess.list2cmdline(["python", *sys.argv]), evidence="SIM", tool="Vivado xsim 2022.2", status="RUNNING")
save = lambda: (out / "meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8", newline="\n")
save()


def vivado(work, tool, *a, log):
    with open(out / log, "ab") as f:
        r = subprocess.run([str(Path(run_soc.VIV) / f"{tool}.bat"), *map(str, a)], cwd=work, stdout=f, stderr=subprocess.STDOUT)
    if r.returncode:
        raise RuntimeError(f"{tool} failed, see {out / log}")


def old(work):
    pkg = ["fault_v_pkg.sv", "a_stream_pkg.sv"]
    rtl = [DEMO / "rtl" / f for f in pkg] + sorted(p for p in (DEMO / "rtl").glob("*.sv") if p.name not in pkg)
    for f in (DEMO / "programs/stream_demo.mem", DEMO / "verify/expected_uart.mem", DEMO / "verify/expected_cycles.mem"):
        shutil.copy(f, work)
    src = [*rtl, DEMO / "board/fault_v_reset.sv", DEMO / "board/fault_v_payload.sv", DEMO / "verify/tb_cnn.sv"]
    vivado(work, "xvlog", "--sv", *src, log="old_compile.log")
    vivado(work, "xelab", "tb_cnn", "-s", "tb_cnn", "--debug", "off", log="old_compile.log")
    vivado(work, "xsim", "tb_cnn", "-runall", log="old_sim.log")
    text = (out / "old_sim.log").read_text(errors="replace")
    c = [int(v) for v in re.findall(r"^CNN SELECTOR \d+ PASS cycles=(\d+)", text, re.M)]
    assert "CNN BENCHMARK PASSED: 1836 UART BYTES / 12 SELECTIONS" in text and len(c) == 12 and "Fatal" not in text
    return dict(rv32i=c[0:4], custom=c[4:8], stream=c[8:12], rom_sha256=sha(DEMO / "programs/stream_demo.mem"))


def new(work):
    r = subprocess.run([sys.executable, "-I", str(HERE / "port_cnn10.py"), str(out), str(n)], capture_output=True, text=True)
    (out / "port.log").write_text(r.stdout + r.stderr, encoding="utf-8")
    assert r.returncode == 0, "the ported model is not equal to the 1.0 arithmetic"
    ref, nh, K = np.load(out / "logits_v1.npy"), n + 4, 4
    name, params = out.name, {"CPU_REQ_REG": 1, "CPU_REQ_DEC": 1}
    r = subprocess.run([sys.executable, str(SOC / "run_soc.py"), name, str(out / "model.json"), "20", str(out / "stream.npy"), str(nh),
                        "--fw-flags=-DSTAMP", "--rtl-params=" + ",".join(f"{k}:{v}" for k, v in params.items()), "--prepare-only=1"],
                       capture_output=True, text=True)
    (out / "prepare.log").write_text(r.stdout + r.stderr, encoding="utf-8")
    assert r.returncode == 0, "prepare failed"
    w = SOC / f"work_{name}"
    try:
        man = json.loads((w / "compiled/manifest.json").read_text())
        shutil.copy(w / "compiled/manifest.json", out / "fv2c_manifest.json")
        a, fw = (w / "soc_args.txt").read_text().split(), K + 6              # words of a stamped hop, as benchmarks/g10/run_g10.py
        a[7], a[8] = str(fw - 2), str(nh * 20000 + 200000)
        (w / "soc_args.txt").write_text(" ".join(a) + "\n")
        run_soc.top_wrapper(str(w), params)
        vivado(w, "xvlog", "--sv", *run_soc.rtl_files(), "tb_top.sv", log="new_compile.log")
        vivado(w, "xelab", "tb_top", "-s", "tb_top", "--debug", "off", log="new_compile.log")
        vivado(w, "xsim", "tb_top", "-runall", log="new_sim.log")
        images = {f: sha(w / f) for f in ("imem.hex", "dmem.hex", "stream.hex", "compiled/fw.elf")}
    finally:
        shutil.rmtree(w, ignore_errors=True)
    text = (out / "new_sim.log").read_text(errors="replace")
    assert not re.search(r"^(ERROR|SEQERR|HALT|TIMEOUT)", text, re.M)
    ws = [(int(c), int(v, 16)) for c, v in re.findall(r"^OUT (\d+) ([0-9a-f]+)", text, re.M)]
    macs = [int(v) for v in re.findall(r"^MACS \d+ (\d+)", text, re.M)]
    assert len(ws) == nh * fw and len(macs) == nh
    l2, busy, wrong = [], [], 0
    for h in range(nh):
        f = ws[h * fw:(h + 1) * fw]
        assert f[0][1] == 0xF3000000 | h and f[1][1] == 0xF2000000 | h and f[7][1] == 0xF4000000 | h
        z = [v - (1 << 32) if v >> 31 else v for _, v in f[2:6]]
        wrong += z != ref[h].tolist() or f[6][1] != int(ref[h].argmax())
        l2.append(f[6][0] - f[0][0])
        busy.append(f[8][1])
    l3 = [ws[(h + 1) * fw][0] - ws[h * fw][0] for h in range(nh - 1)]
    return dict(windows=nh, wrong=wrong, l2_demo_cases=l2[:4], l2_median=statistics.median(l2), l2_min=min(l2), l2_max=max(l2),
                window_period_median=statistics.median(l3), engine_busy_per_window=statistics.median(b - a for a, b in zip(busy, busy[1:])),
                engine_macs_per_window=statistics.median(b - a for a, b in zip(macs, macs[1:])),
                cycles_from_reset_to_first_stamp=ws[0][0], rtl_params=params, fw_flags="-DSTAMP", budget=man["budget"], sha256=images)


res, err = {}, []


def job(key, fn):
    try:
        with tempfile.TemporaryDirectory(dir=V2 / "benchmarks/cnn10", ignore_cleanup_errors=True) as t:
            res[key] = fn(Path(t))
    except Exception as e:  # noqa: BLE001
        err.append(f"{key}: {type(e).__name__}: {e}")


t0 = time.time()
ts = [threading.Thread(target=job, args=a) for a in (("old", old), ("new", new))]
[t.start() for t in ts]
[t.join() for t in ts]
if not err:
    o, w = res["old"], res["new"]
    res["cases"] = [dict(case=i, rv32i=o["rv32i"][i], custom=o["custom"][i], stream=o["stream"][i], new=w["l2_demo_cases"][i],
                         new_vs_stream=round(o["stream"][i] / w["l2_demo_cases"][i], 2),
                         fewer_cycles_percent=round(100 * (1 - w["l2_demo_cases"][i] / o["stream"][i]), 1)) for i in range(4)]
ok = not err and res["new"]["wrong"] == 0
meta.update(status="PASS" if ok else "FAIL", errors=err, wall_s=round(time.time() - t0, 1), result=res,
            sources={str(p.relative_to(REPO)).replace("\\", "/"): sha(p) for p in (HERE / "port_cnn10.py", HERE / "run_cnn10.py", SOC / "run_soc.py",
                     SOC / "tb_soc.sv", V2 / "tools/fv2c.py", V2 / "runtime/fw2/fv2_main.c", V2 / "rtl/soc/fv2_soc.sv", V2 / "rtl/state/fv2_seq.sv")})
save()
print(out, meta["status"], err)
print(json.dumps(res.get("cases")), json.dumps({k: v for k, v in res.get("new", {}).items() if k not in ("budget", "sha256")}))
sys.exit(not ok)
