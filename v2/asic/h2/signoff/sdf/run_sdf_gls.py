"""PRESILICON P1: so2 gate-level simulation with SDF back-annotation (C08, as E45's functional GLS).
Usage (repo root, PowerShell): ../venv/Scripts/python.exe -B v2/asic/h2/signoff/sdf/run_sdf_gls.py <tt_nom|ff_min|ss_max> <period_ns>
The SDF files are written by run_sdf_h2.sh (WSL) into ~/fv2_asic/ppa/<FV2_PPA>/p860x590k5r/signoff/so2/sdf/ and read from there.
Cell models: sky130_fd_sc_hd.v WITHOUT FUNCTIONAL/UNIT_DELAY (specify blocks and timing checks active). The SRAM simulation
model has no specify block: its delays are the model's own constants, not annotated (stated limitation).
"""
import json, os, re, subprocess, sys, tempfile, hashlib
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

PPA = os.environ.get('FV2_PPA') or 'h2'
TOP = os.environ.get('FV2_TOP') or 'fault_v_asic_top'

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from wire_delays import fold, probe, probe_result  # noqa: E402
V2 = HERE.parents[3]
ROOT = V2.parent
SRC = ROOT.parent / "gls_inputs_so2"
RTL = ROOT.parent / "fault-v/v2/verify/soc/work_dse_C08_sp"
VIV = Path("D:/Xilinx/Vivado/2022.2/bin")
NET = f"{TOP}.nl.v"
CORNER, PERIOD = sys.argv[1], float(sys.argv[2])
assert CORNER in ("tt_nom", "ff_min", "ss_max")
SDF = Path(r"\\wsl.localhost\Ubuntu-D\home") / f"anton/fv2_asic/ppa/{PPA}/p860x590k5r/signoff/so2/sdf" / f"so2_{CORNER}.sdf"
stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
out = V2 / "evidence/runs" / f"p1_sdf_gls_{CORNER}_{int(PERIOD)}ns_{stamp}_{uuid4().hex[:6]}"
out.mkdir(parents=True)
print(out, flush=True)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


meta = dict(commit=git("rev-parse", "HEAD"), dirty=git("status", "--porcelain"),
            command=subprocess.list2cmdline([sys.executable, "-B", *sys.argv]),
            evidence="SIM", commands=[], period_ns=PERIOD, corner=CORNER, sdf=None, status="incomplete", hashes={})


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
    files = [SRC / "SHA256SUMS", HERE / "tb_sdf.sv", HERE / "wire_delays.py", Path(__file__), SDF]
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
    meta["sdf"] = dict(path=str(SDF), sha256=sha(SDF))
    for model in ("primitives.v", "sky130_fd_sc_hd.v"):
        (work / model).write_text((SRC / model).read_text().replace("`default_nettype none", "`default_nettype wire"))
    # The timing (non-FUNCTIONAL) branch of the lpflow cells refers to VPWR without power pins and does not compile in
    # xsim. The netlist instantiates no lpflow cell (asserted), so those modules are dropped.
    assert "sky130_fd_sc_hd__lpflow" not in (SRC / NET).read_text()
    cells = (work / "sky130_fd_sc_hd.v").read_text()
    cells, dropped = re.subn(r"^module sky130_fd_sc_hd__lpflow\w*.*?^endmodule", "", cells, flags=re.M | re.S)
    (work / "sky130_fd_sc_hd.v").write_text(cells)
    meta["dropped_unused_cell_modules"] = dict(pattern="sky130_fd_sc_hd__lpflow*", count=dropped)
    # OpenSTA leaves the typ value empty in the VOLTAGE/PROCESS/TEMPERATURE header triplets ("1.800::1.800"), which the
    # xsim SDF parser rejects; the delay triplets are complete (-include_typ). Fill typ = min in those header lines only.
    sdf = SDF.read_text()
    head, body = sdf[:2000], sdf[2000:]
    head, nfix = re.subn(r'(\d+\.\d+)::(\d+\.\d+)', r'\1:\1:\2', head)
    assert nfix == 3 and "::" not in body[:10_000_000]
    # The SRAM simulation model has no specify block, so xsim cannot place its IOPATH/TIMINGCHECK entries and refuses
    # the whole file. Drop the SRAM CELL blocks (18 macros; their delays come from the model's own constants).
    blocks = (head + body).split("\n (CELL\n")
    keep = [blocks[0]] + [b for b in blocks[1:] if 'CELLTYPE "sky130_sram_2kbyte_1rw1r_32x512_8"' not in b]
    dropped = len(blocks) - len(keep)
    assert dropped == 18, dropped
    text = "\n (CELL\n".join(keep)
    # xsim ignores INTERCONNECT without a message (found 2026-12-23 on H2C): the runs of 2026-12-17 had cell delays only.
    text, counts = fold(text, CORNER == "ff_min")
    meta["sdf"].update(counts)
    code, meta["delay_probe_expected_ps"] = probe((SRC / NET).read_text(), SDF.read_text(), CORNER == "ff_min")
    (work / "probe.svh").write_text(code)
    # Measured (2026-12-17, one-buffer tests in xsim 2022.2): with (TIMESCALE 1ns) or (TIMESCALE 1ps), xsim applies every SDF
    # value 1000x too small (IOPATH 3.3 ns -> 3.3 ps; 3300 at 1ps -> 3.3 ps) while still reporting the annotation as
    # successful. Values multiplied by 1000 under (TIMESCALE 1ns) land exactly (3.3 ns, 0.727 ns). Runs before this fix
    # (TT/FF PASS 2026-12-17 11:26-11:40) therefore ran with near-zero delays and do not count as timed GLS.
    triple = re.compile(r"\((-?\d+(?:\.\d*)?):(-?\d+(?:\.\d*)?):(-?\d+(?:\.\d*)?)\)")
    def k(m):
        return "(" + ":".join(f"{float(v) * 1000:.4f}" for v in m.groups()) + ")"
    text, nscaled = triple.subn(k, text)
    assert nscaled > 500_000, nscaled
    meta["sdf"]["xsim_value_scale"] = 1000
    meta["sdf"]["triples_scaled"] = nscaled
    (work / "so2.sdf").write_text(text)
    meta["sdf"]["sram_cell_blocks_dropped"] = dropped
    meta["sdf"]["cell_blocks_kept"] = len(keep) - 1
    meta["sdf"]["header_typ_filled"] = nfix
    run("xvlog", "primitives.v", "sky130_fd_sc_hd.v", next(SRC.glob("*sim_model.v")), SRC / NET, log="cells")
    # xvlog.bat splits "-d NAME=value" at "=", so the half period goes in a define file compiled first.
    # SDF_PROBE=1 (environment) adds the IMEM bank 0 pin trace of tb_sdf.sv (diagnosis only; recorded in meta).
    trace = os.environ.get("SDF_PROBE") == "1"
    meta["probe"] = trace
    (work / "defs.sv").write_text(f"`define HALF {PERIOD/2}\n" + ("`define PROBE\n" if trace else ""))
    defines = []
    if os.environ.get("FV2_TOP"):
        (work / "top.sv").write_text(f"`define FV2_TOP {TOP}\n")
        defines.append("top.sv")
    run("xvlog", "--sv", "-i", work, *defines, "defs.sv", HERE / "tb_sdf.sv")
    kind = "-sdfmin" if CORNER == "ff_min" else "-sdfmax"
    # xelab.bat also splits at "=", so the SDF option goes through an options file.
    (work / "elab.f").write_text(f"{kind} /tb_gls/dut=so2.sdf\n")
    run("xelab", "tb_gls", "-s", "gls", "--timescale", "1ns/1ps", "-f", "elab.f", log="elab")
    elab = (out / "elab.log").read_text(errors="replace")
    meta["sdf_elab"] = dict(errors=len(re.findall(r"^ERROR", elab, re.M)), warnings=len(re.findall(r"^WARNING", elab, re.M)),
                            annotation_lines=[l for l in elab.splitlines() if "SDF" in l or "sdf" in l][:40])
    save()
    cmd = list(map(str, [VIV / "xsim.bat", "gls", "-runall"]))
    meta["commands"].append(cmd); save()
    with (out / "check.log").open("wb") as f:
        rc = subprocess.run(cmd, cwd=work, stdout=f, stderr=subprocess.STDOUT).returncode
    txt = (out / "check.log").read_text(errors="replace")
    viol = re.findall(r"Timing violation in scope (\S+).*?\$(setuphold|setup|hold|width|recrem|recovery|removal|period)", txt)
    kinds = {}
    for _, k in viol:
        kinds[k] = kinds.get(k, 0) + 1
    meta["timing_violations"] = dict(total=len(re.findall(r"Timing violation", txt)), by_check=kinds,
                                     first=[l for l in txt.splitlines() if "Timing violation" in l][:20])
    meta["x_on_outputs"] = len(re.findall(r"^OUT \d+ \S*[xX]", txt, re.M))
    rows = re.findall(r"^OUT (\d+) (\S+)", txt, re.M)
    actual = [w.lower() for _, w in rows]
    meta["words"] = dict(expected=len(expected), observed=len(actual), matching=sum(a == b for a, b in zip(expected, actual)))
    meta["fatal"] = re.findall(r"^(?:Fatal|ERROR).*", txt, re.M)[:5]
    meta["xsim_rc"] = rc
    ok = actual == expected and re.search(r"^WAIT \d+ 128 24$", txt, re.M) and not meta["fatal"]
    meta["status"] = "PASS" if ok and meta["timing_violations"]["total"] == 0 else ("words_match" if ok else "FAIL")
    meta["delay_probe_simulated_ps"], acting = probe_result(txt, meta["delay_probe_expected_ps"])
    if not acting:
        meta["status"] = "delays not in the simulation"
    save()
    print(json.dumps({k: meta[k] for k in ("corner", "period_ns", "status", "words", "timing_violations", "x_on_outputs", "delay_probe_expected_ps", "delay_probe_simulated_ps")}, indent=1)[:3000])
