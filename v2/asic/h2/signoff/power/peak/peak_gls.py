"""P6 peak power: the E45 so2 gate-level simulation (gls/run_gls.py; preparation and comparison copied unchanged),
with the SAIF capture split into short windows.

Usage: ../venv/Scripts/python.exe -B v2/asic/h2/signoff/power/peak/peak_gls.py [W [FIRST N]]
  W      window length in clock periods (default 1000)
  FIRST  first window start (clock periods from time zero; default: the E45 active start)
  N      number of windows (default: cover the E45 active interval)
Each window gives <name>.saif (xsim) and <name>.pins.saif.gz (instance pins, as gls/map_saif.py builds them).
Power per window: peak/run_power_windows.sh.
"""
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

HERE = Path(__file__).resolve().parent.parent / "gls"
PEAK = Path(__file__).resolve().parent
V2 = HERE.parents[4]
ROOT = V2.parent
SRC = ROOT.parent / "gls_inputs_so2"
RTL = ROOT.parent / "fault-v/v2/verify/soc/work_dse_C08_sp"
VIV = Path("D:/Xilinx/Vivado/2022.2/bin")
NET = f"{TOP}.nl.v"
stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
out = V2 / "evidence/runs" / f"p6_peak_gls_{stamp}_{uuid4().hex[:6]}"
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
    files = [SRC / "SHA256SUMS", HERE / "tb_gls.sv", Path(__file__), HERE / "run_gls.py"]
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




def expand(folder, windows):
    """gls/map_saif.py expand(), generalized from (active, idle) to a list of (name, cycles)."""
    netlist = next(Path(p) for p in meta["hashes"] if p.endswith(".nl.v"))
    assert sha(netlist) == meta["hashes"][str(netlist)]
    nl = netlist.read_text()
    cells = re.findall(r"^ sky130_\w+ (\\?\S+) +\(([^;]*)\);", nl, re.M)
    assert len(cells) == 317265
    stats = {}
    for kind, cycles in windows:
        raw = folder / (kind + ".saif")
        lines = raw.read_text().splitlines()
        assert f"   (DURATION  {cycles*40000})" in lines, kind
        nets = {}
        for row in lines[14:-4]:
            name, activity = row.strip()[1:-1].split(" ", 1)
            nets[name.replace("\\", "")] = activity
        assert len(nets) == 82733 + 108 and f"(TC {2*cycles})" in nets["clk"], kind
        dest = folder / (kind + ".pins.saif.gz")
        pins = 0
        with dest.open("wb") as stream, gzip.GzipFile(fileobj=stream, mode="wb", mtime=0, compresslevel=5) as f:
            f.write(("\n".join(lines[:-3]) + "\n").encode())
            for inst, body in cells:
                if not body.strip():
                    continue
                name = inst.lstrip("\\").replace("[", "\\[").replace("]", "\\]")
                entries = []
                for port, arg in re.findall(r"\.(\w+)\(([^)]*)\)", body):
                    wires = arg.strip().strip("{}").split(",")
                    for i, wire in enumerate(reversed(wires)):
                        pin = port if len(wires) == 1 else f"{port}\\[{i}\\]"
                        entries.append(f"({pin} {nets[wire.strip().lstrip(chr(92))]})")
                assert entries and len(re.findall(r"\.\w+\(", body)) == body.count("(")
                f.write((f"(INSTANCE {name} (NET\n" + "\n".join(entries) + "))\n").encode())
                pins += len(entries)
            f.write(b")))\n")
        stats[kind] = dict(cycles=cycles, pins_saif=dest.name, pins_sha256=sha(dest), pins=pins,
                           toggling_nets=sum("(TC 0)" not in v for v in nets.values()))
        raw.unlink()          # the raw xsim SAIF is about 6.7 MB per window; the pin file keeps the data
    return stats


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
    W = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
    first = int(sys.argv[2]) if len(sys.argv) > 2 else start
    n = int(sys.argv[3]) if len(sys.argv) > 3 else -(-(stop - start) // W)
    windows = []
    for k in range(n):
        a = first + k * W
        b = min(a + W, stop) if len(sys.argv) <= 2 else a + W
        if b > a:
            windows.append((f"w{a}_{b}", b - a))
    assert windows and first >= start and first + sum(c for _, c in windows) <= idle
    meta.update(status="matched", matching=24, active=[start, stop], idle=[idle, idle+1000], window_cycles=W,
                windows=[[nm, c] for nm, c in windows])
    save()
    script = """proc register_dut {} {
    current_scope /tb_gls/dut
    set nets [get_objects *]
    set count [llength $nets]
    for {set i 0} {$i < $count} {incr i 1000} {
        log_saif [lrange $nets $i [expr {$i+999}]]
    }
}
""" + f"run {first*40} ns\n"
    for nm, c in windows:
        script += f"open_saif {nm}.saif\nregister_dut\nrun {c*40} ns\nclose_saif\n"
    script += "run -all\nquit\n"
    (out / "capture.tcl").write_text(script)
    run("xsim", "gls", "-tclbatch", (out / "capture.tcl").as_posix(), log="replay")
    if compare("replay", expected) != (cycles, idle):
        raise SystemExit("Replay cycle mismatch")
    for nm, _ in windows:
        shutil.copyfile(work / (nm + ".saif"), out / (nm + ".saif"))
    meta["mapped"] = expand(out, windows)
    meta["status"] = "captured"
    save()
