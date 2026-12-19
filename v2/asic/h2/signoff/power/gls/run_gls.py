"""Run from the sparse checkout with ../venv/Scripts/python.exe -B."""
from map_saif import expand
import gzip
import shutil
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import os
PPA = os.environ.get('FV2_PPA') or 'h2'
TOP = os.environ.get('FV2_TOP') or 'fault_v_asic_top'

HERE = Path(__file__).resolve().parent
V2 = HERE.parents[4]
ROOT = V2.parent
SRC = ROOT.parent / "gls_inputs_so2"
RTL = ROOT.parent / "fault-v/v2/verify/soc/work_dse_C08_sp"
VIV = Path("D:/Xilinx/Vivado/2022.2/bin")
NET = f"{TOP}.nl.v"
stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
out = V2 / "evidence/runs" / f"e45_gls_{stamp}_{uuid4().hex[:6]}"
out.mkdir(parents=True)
print(out, flush=True)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


meta = dict(commit=git("rev-parse", "HEAD"), dirty=git("status", "--porcelain"),
            command=subprocess.list2cmdline([sys.executable, "-B", *sys.argv]),
            evidence="SIM", commands=[], period_ns=40, status="incomplete", hashes={})


def save():
    (out / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")


def run(tool, *args, log=None):
    cmd = list(map(str, [VIV / (tool + ".bat"), *args]))
    meta["commands"].append(cmd)
    save()
    print(tool, flush=True)
    with (out / ((log or tool) + ".log")).open("wb") as f:
        subprocess.run(cmd, cwd=work, stdout=f, stderr=subprocess.STDOUT, check=True)


def prepare():
    files = [SRC / "SHA256SUMS", HERE / "tb_gls.sv", Path(__file__)]
    for line in files[0].read_text().splitlines():
        digest, name = line.split()
        assert sha(SRC / name) == digest
        files.append(SRC / name)
    assert sha(SRC / NET) == "da1173e0ee49f369bce04445b8b6a7a19ff5c80cef998ef4dd7ce0bee63d4c0c"
    files.extend(RTL / n for n in ("imem.hex", "dmem.hex", "compiled/scratch.hex",
                                    "stream.hex", "result.json", "soc.log", "tb_top.sv"))
    meta["hashes"] = {str(p): sha(p) for p in files}
    save()
    result = json.loads((RTL / "result.json").read_text())
    assert result["verdict"] == "PASS" and result["hops_ok"] == 12 and result["hop"] == 256
    expected = re.findall(r"^OUT \d+ ([a-fA-F0-9]{8})", (RTL / "soc.log").read_text(), re.M)
    assert len(expected) == 144
    samples = (RTL / "stream.hex").read_text().split()[:128]
    assert len(samples) == 128
    (work / "stream.hex").write_text("\n".join(samples) + "\n")
    nl = (SRC / NET).read_text()
    lines = ["initial begin"]
    for mem, count in (("imem", 8), ("dmem", 8), ("scratch", 2)):
        data = (RTL / ("compiled" if mem == "scratch" else "") / (mem + ".hex")).read_text().split()
        assert len(data) == (213 if mem == "imem" else count * 512)
        data.extend(["00000000"] * (count * 512 - len(data)))
        for i in range(count):
            file = f"{mem}{i}.hex"
            (work / file).write_text("\n".join(data[i*512:(i+1)*512]) + "\n")
            lines.append(f'  $readmemh("{file}", dut.\\u_soc.u_{mem}.banks[{i}].u_sram .mem);')
    lines.append("end")
    for i in range(32):
        addr = "c_req_addr" if i >= 2 else "u_cpu.aluout"
        for name, net in (("instruction", "retire_instruction"), ("address", addr), ("operand", "u_cpu.b_reg")):
            lines.append(f"assign {name}[{i}] = dut.\\u_soc.{net}[{i}] ;")
    pins = re.findall(r"\.D\((\w+)\),\s+\.Q\(\\u_soc.u_cpu.mdr\[(\d+)\] ", nl)
    assert sorted(int(i) for _, i in pins) == list(range(32))
    lines.append("task inject_sample; begin")
    lines.extend(f"force dut.{net} = samples[inputs_done][{i}];" for net, i in pins)
    lines.append("end endtask\ntask release_sample; begin")
    lines.extend(f"release dut.{net};" for net, i in pins)
    lines.append("end endtask")
    (work / "so2.svh").write_text("\n".join(lines) + "\n")
    return expected[:24]


def compare(label, expected):
    txt = (out / (label + ".log")).read_text(errors="replace")
    rows = re.findall(r"^OUT (\d+) (\S+)", txt, re.M)
    actual = [w.lower() for _, w in rows]
    wait = re.search(r"^WAIT (\d+) 128 24$", txt, re.M)
    ok = actual == expected and wait and not re.search(r"^(?:Fatal|ERROR):", txt, re.M)
    record = dict(expected=expected, observed=actual, cycles=[int(c) for c, _ in rows],
                  matching=sum(a == b for a, b in zip(expected, actual)), passed=bool(ok))
    (out / (label + ".json")).write_text(json.dumps(record, indent=2) + "\n")
    if not rows:
        meta.update(status=label + " did not produce output")
        save()
        raise SystemExit("No simulator output, inspect " + str(out))
    if not ok:
        meta.update(status="comparison failed", matching=record["matching"])
        save()
        raise SystemExit("Output check failed, see " + str(out))
    return record["cycles"], int(wait[1])


with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
    work = Path(tmp)
    save()
    expected = prepare()
    for model in ("primitives.v", "sky130_fd_sc_hd.v"):
        (work / model).write_text((SRC / model).read_text().replace("`default_nettype none", "`default_nettype wire"))
    run("xvlog", "-d", "FUNCTIONAL", "-d", "UNIT_DELAY", "primitives.v", "sky130_fd_sc_hd.v",
        next(SRC.glob("*sim_model.v")), SRC / NET, log="cells")
    defines = []
    if os.environ.get("FV2_TOP"):
        (work / "top.sv").write_text(f"`define FV2_TOP {TOP}\n")
        defines.append("top.sv")
    run("xvlog", "--sv", "-i", work, *defines, HERE / "tb_gls.sv")
    run("xelab", "tb_gls", "-s", "gls", "--debug", "typical", "--timescale", "1ns/1ps")
    run("xsim", "gls", "-runall", log="check")
    cycles, idle = compare("check", expected)
    start, stop = cycles[11], cycles[23]
    meta.update(status="matched", matching=24, active=[start, stop], idle=[idle, idle+1000],
                sim_time_ns=(idle+1500)*40)
    save()
    # Keep xsim from expanding the entire design in a single Tcl command.
    script = """proc register_dut {} {
    current_scope /tb_gls/dut
    set nets [get_objects *]
    set count [llength $nets]
    puts "DUT objects $count"
    for {set i 0} {$i < $count} {incr i 1000} {
        log_saif [lrange $nets $i [expr {$i+999}]]
        if {$i % 100000 == 0} {puts "Registered from $i"}
    }
}
""" + f"""run {start*40} ns
open_saif active.saif
register_dut
run {(stop-start)*40} ns
close_saif
run {(idle-stop)*40} ns
open_saif idle.saif
register_dut
run 40000 ns
close_saif
run -all
quit
"""
    (out / "capture.tcl").write_text(script)
    run("xsim", "gls", "-tclbatch", (out / "capture.tcl").as_posix(), log="replay")
    if compare("replay", expected) != (cycles, idle):
        raise SystemExit("Replay cycle mismatch")
    meta["saif"] = {}
    for name in ("active.saif", "idle.saif"):
        src = work / name
        dst = out / name
        if src.stat().st_size > 50_000_000:
            dst = dst.with_suffix(".saif.gz")
            with src.open("rb") as f, gzip.open(dst, "wb", compresslevel=5) as g:
                shutil.copyfileobj(f, g)
        else:
            shutil.copyfile(src, dst)
        meta["saif"][dst.name] = sha(dst)
        save()
    meta["status"] = "captured"
    save()

expand(out)
(out / ".gitattributes").write_text("*.saif binary\n")
# The WSL script uses read-only mounts and does not run report_power.
cmd = ["wsl", "-d", "Ubuntu-D", "--", "bash",
       (HERE / "check_import.sh").relative_to(ROOT).as_posix(), out.relative_to(ROOT).as_posix()]
meta = json.loads((out / "meta.json").read_text())
meta["commands"].append(cmd)
meta["hashes"][str(HERE / "check_import.sh")] = sha(HERE / "check_import.sh")
save()
subprocess.run(cmd, check=True, cwd=ROOT)
for kind in ("active", "idle"):
    lines = (out / (kind + ".pins.import.log")).read_text().splitlines()
    start = lines.index("Unannotated pins:") + 1
    unannotated = {line.strip() for line in lines[start:] if line.startswith(" ")}
    disconnected = {line[5:].replace("\\", "") for line in lines if line.startswith("OPEN ")}
    assert unannotated == disconnected and len(disconnected) == 878
    assert "Annotated 275773 pin activities." in lines
meta.update(status="import verified", annotated=275773, disconnected=878)
save()
