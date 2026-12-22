"""P6 activity for H2C: the B10 speech workload on the signed-off netlist, driven only through the Wishbone.

../venv/Scripts/python.exe -B v2/asic/h2c/signoff/power/run_gls.py rtl|gate <work dir of run_g10.py B10> [netlist] [renamed prefix]
rtl  : the same bench on the H2C RTL (reference for the outputs over this interface)
gate : functional gate-level simulation, SAIF of two windows, expanded to instance pins for OpenSTA
sdf  : gate level with the delays and timing checks of the routed layout: ... sdf <work dir> <netlist> <x.sdf of ../../h2/signoff/sdf/run_sdf_h2.sh>
       <tt_nom|ff_min|ss_max> [period_ns]. PASS needs all outputs right and no timing violation. The SRAM model has no specify block: its own constants, not annotated.
       A period other than 40 ns is a control: it runs the boot and the first steps of the core only and must report violations.
Outputs are compared word by word with the oracle-checked H2 RTL run of the same firmware (logits and class of every hop).
Receipt v2/evidence/runs/p6_h2c_gls_<mode>_<utc>_<id>/. Evidence class SIM.
"""
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from uuid import uuid4

HERE = Path(__file__).resolve().parent
V2 = HERE.parents[3]
sys.path.insert(0, str(V2 / "asic/h2/signoff/sdf"))
from wire_delays import BLOCK, TRIPLE, fold, probe, probe_result  # noqa: E402
ROOT = V2.parent
LIB = ROOT.parent / "gls_inputs_so2"
VIV = Path("D:/Xilinx/Vivado/2022.2/bin")
mode, ref = sys.argv[1], Path(sys.argv[2]).resolve()
net = Path(sys.argv[3]).resolve() if mode in ("gate", "sdf") else None
sdf, corner = (Path(sys.argv[4]), sys.argv[5]) if mode == "sdf" else (None, None)
assert mode in ("rtl", "gate", "sdf") and corner in (None, "tt_nom", "ff_min", "ss_max")
period = float(sys.argv[6]) if sdf and len(sys.argv) > 6 else 40.0
stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
out = V2 / "evidence/runs" / ((f"p1_h2c_sdf_{corner}" + ("" if period == 40 else "_control") if sdf else f"p6_h2c_gls_{mode}") + f"_{stamp}_{uuid4().hex[:6]}")
out.mkdir(parents=True)
print(out, flush=True)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def git(*a):
    return subprocess.check_output(["git", *a], cwd=ROOT, text=True).strip()


models = [LIB / "primitives.v", LIB / "sky130_fd_sc_hd.v", LIB / "sky130_sram_2kbyte_1rw1r_32x512_8_sim_model.v"]
inputs = [HERE / "tb_gls.sv", Path(__file__), V2 / "asic/h2/signoff/sdf/wire_delays.py", ref / "imem.hex", ref / "dmem.hex", ref / "compiled/scratch.hex",
          ref / "stream.hex", ref / "soc.log", *([net, *models] if net else []), *([sdf] if sdf else [])]
meta = dict(commit=git("rev-parse", "HEAD"), dirty=git("status", "--porcelain", "--untracked-files=no"),
            command=subprocess.list2cmdline([sys.executable, "-B", *sys.argv]), evidence="SIM", mode=mode, period_ns=period,
            hashes={str(p): sha(p) for p in inputs}, status="incomplete")


def save():
    (out / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")


def tool(work, name, *a, log):
    with open(out / (log + ".log"), "wb") as f:
        r = subprocess.run([str(VIV / (name + ".bat")), *map(str, a)], cwd=work, stdout=f, stderr=subprocess.STDOUT)
    if r.returncode:
        raise SystemExit(f"{name} failed, see {out / (log + '.log')}")


save()
words = lambda p: Path(p).read_text().split()
imem, dmem, scratch, stream = words(ref / "imem.hex"), words(ref / "dmem.hex"), words(ref / "compiled/scratch.hex"), words(ref / "stream.hex")
expect = [w for w in re.findall(r"^OUT \d+ ([0-9a-f]{8})", (ref / "soc.log").read_text(), re.M)]
HOP, FRAME, K = 64, 16, 10
hops = len(stream) // HOP
assert len(expect) == hops*FRAME and all(expect[i*FRAME].startswith("f3") for i in range(hops))


def logits(ws):
    """F2 stamp, logits, class of every hop; the F3/F4 stamps carry timing and depend on how fast samples arrive."""
    return [ws[i*FRAME+1:i*FRAME+3+K] for i in range(len(ws)//FRAME)]


def check(log):
    text = (out / (log + ".log")).read_text(errors="replace")
    rows = re.findall(r"^OUT (\d+) ([0-9a-fx]{8})", text, re.M)
    marks = {k: int(v) for k, v in re.findall(r"^(BOOTED|FED|DONE|QUIET) (\d+)", text, re.M)}
    ok = logits([w for _, w in rows]) == logits(expect) and len(rows) == len(expect) and "QUIET" in marks \
        and re.search(r"^STATUS 00000001", text, re.M) and not re.search(r"^(Fatal|ERROR)", text, re.M)
    classes = [int(rows[i*FRAME+2+K][1], 16) for i in range(len(rows)//FRAME)]
    ends = [int(rows[i*FRAME+2+K][0]) for i in range(len(rows)//FRAME)]
    res = dict(ok=bool(ok), words=len(rows), hops=len(rows)//FRAME, classes=classes, class_cycles=ends, marks=marks)
    (out / (log + ".json")).write_text(json.dumps(res, indent=2) + "\n")
    print(log, res, flush=True)
    if not ok:
        meta["status"] = log + " mismatch"
        save()
        raise SystemExit("output check failed")
    return res


def annotated(text):
    """The adjustments of h2/signoff/sdf/run_sdf_gls.py, with its reasons: typ in the header, no SRAM blocks, wire delays moved into the receiving
    cells, values x 1000 (xsim 2022.2)."""
    head, n1 = re.subn(r"(\d+\.\d+)::(\d+\.\d+)", r"\1:\1:\2", text[:2000])
    blocks = (head+text[2000:]).split(BLOCK)
    keep = [blocks[0]]+[b for b in blocks[1:] if 'CELLTYPE "sky130_sram_2kbyte_1rw1r_32x512_8"' not in b]
    text, counts = fold(BLOCK.join(keep), corner == "ff_min")
    assert counts["wire_delays"] > 200_000 and counts["checks_with_wire_delay"] > 40_000, counts
    text, n2 = TRIPLE.subn(lambda m: "("+":".join(f"{float(v)*1000:.4f}" for v in m.groups())+")", text)
    assert n1 == 3 and len(blocks)-len(keep) == 18 and n2 > 500_000, (n1, len(blocks)-len(keep), n2)
    return text, dict(header_typ_filled=n1, sram_cell_blocks_dropped=18, cell_blocks_kept=len(keep)-1, triples_scaled=n2, xsim_value_scale=1000, **counts)


def expand(raw, dest, netlist, cycles):
    """xsim reports flat nets; OpenSTA wants instance pins. Same method as H2's map_saif.py, sizes taken from the netlist."""
    lines = raw.read_text().splitlines()
    assert f"   (DURATION  {cycles*40000})" in lines, [x for x in lines[:14]]
    nets = {}
    for row in lines[14:-4]:
        name, activity = row.strip()[1:-1].split(" ", 1)
        nets[name.replace("\\", "")] = activity
    assert f"(TC {2*cycles})" in nets["clk"], nets["clk"]
    pins = instances = missing = 0
    with open(dest, "wb") as stream, gzip.GzipFile(fileobj=stream, mode="wb", mtime=0, compresslevel=5) as f:
        f.write(("\n".join(lines[:-3]) + "\n").encode())
        for inst, body in re.findall(r"^ sky130_\w+ (\\?\S+) +\(([^;]*)\);", netlist, re.M):
            entries = []
            for port, arg in re.findall(r"\.(\w+)\(([^)]*)\)", body):
                wires = arg.strip().strip("{}").split(",")
                for i, wire in enumerate(reversed(wires)):
                    activity = nets.get(re.sub(r"\s+", "", wire).lstrip("\\"))
                    if activity is None:
                        missing += 1
                        continue
                    entries.append(f"({port if len(wires) == 1 else f'{port}[{i}]'.replace('[', chr(92)+'[').replace(']', chr(92)+']')} {activity})")
            if entries:
                name = inst.lstrip("\\").replace("[", "\\[").replace("]", "\\]")
                f.write((f"(INSTANCE {name} (NET\n" + "\n".join(entries) + "))\n").encode())
                instances += 1
                pins += len(entries)
        f.write(b")))\n")
    return dict(sha256=sha(dest), nets=len(nets), pins=pins, instances=instances, pins_without_net=missing,
                toggling=sum("(TC 0)" not in v for v in nets.values()))


with tempfile.TemporaryDirectory(dir=ROOT, ignore_cleanup_errors=True) as tmp:
    work = Path(tmp)
    shutil.copy(HERE / "tb_gls.sv", work)
    (work / "half.svh").write_text(f"`define HALF {period/2}\n" + ("`define IND 3\n`define START 100\n" if sdf else "`define START 0\n"))   # inputs 3 ns after the clock edge: inside the SDC window of every input (1.86 to 3.17 ns)
    for name in ("imem.hex", "dmem.hex", "stream.hex"):
        shutil.copy(ref / name, work)
    (work / "params.txt").write_text(f"{len(imem)} {len(dmem)} {len(stream)} {HOP} {len(expect)}\n")
    assert len(scratch) == 1024
    lines = ["initial begin"]
    for i in range(2):
        (work / f"scratch{i}.hex").write_text("\n".join(scratch[i*512:(i+1)*512]) + "\n")
        path = f"dut.\\u_soc.u_scratch.banks[{i}].u_sram .mem" if net else f"dut.u_soc.u_scratch.banks[{i}].u_sram.mem"
        lines.append(f'  $readmemh("scratch{i}.hex", {path});')
    (work / "scratch.svh").write_text("\n".join(lines + ["end"]) + "\n")
    (work / "probe.svh").write_text("\n")
    if net:
        for m in models[:2]:
            (work / m.name).write_text(m.read_text().replace("`default_nettype none", "`default_nettype wire"))
        if sdf:   # the timing branch of the lpflow cells does not compile in xsim; the netlist has none
            assert "sky130_fd_sc_hd__lpflow" not in net.read_text()
            cells = (work / models[1].name).read_text()
            (work / models[1].name).write_text(re.sub(r"^module sky130_fd_sc_hd__lpflow\w*.*?^endmodule", "", cells, flags=re.M | re.S))
            text, meta["sdf"] = annotated(sdf.read_text())
            (work / "h2c.sdf").write_text(text)
            code, meta["delay_probe_expected_ps"] = probe(net.read_text(), sdf.read_text(), corner == "ff_min")
            (work / "probe.svh").write_text(code)
            (work / "elab.f").write_text(f"{'-sdfmin' if corner == 'ff_min' else '-sdfmax'} /tb_gls/dut=h2c.sdf\n")   # the .bat files split at "="
        tool(work, "xvlog", *([] if sdf else ["-d", "FUNCTIONAL", "-d", "UNIT_DELAY"]), models[0].name, models[1].name, models[2], net, log="cells")
    else:
        sys.path[:0] = [str(V2 / "verify/h2t")]
        from run import sources
        tool(work, "xvlog", "--sv", *sources("h2t")[:-1], HERE.parents[1] / "rtl/fault_v_h2c_top.sv", *( [models[2]] ), log="cells")
    tool(work, "xvlog", "--sv", "-i", work, "tb_gls.sv", log="tb")
    tool(work, "xelab", "tb_gls", "-s", "gls", "--debug", "typical" if mode == "gate" else "off", "--timescale", "1ns/1ps",
         *(["-f", "elab.f"] if sdf else []), log="xelab")
    if period == 40:
        tool(work, "xsim", "gls", "-runall", log="check")
        res = check("check")
        meta.update(status="matched", result=res)
    else:
        (work / "boot.tcl").write_text(f"run {36000*period} ns\nquit\n")
        tool(work, "xsim", "gls", "-tclbatch", "boot.tcl", log="check")
    save()
    if sdf:
        text = (out / "check.log").read_text(errors="replace")
        bad = [l for l in text.splitlines() if "Timing violation" in l]
        elab = (out / "xelab.log").read_text(errors="replace")
        want = meta["delay_probe_expected_ps"]
        got, delays_act = probe_result(text, want)
        meta["delay_probe_simulated_ps"] = got
        meta["annotation"] = [l for l in elab.splitlines() if "sdf" in l.lower()][:10]
        meta.update(corner=corner, timing_violations=len(bad), first_violations=bad[:20], status="matched, timing violations" if bad else "PASS")
        if period != 40:
            # Too fast on purpose, until the first hop is due (cycle 33,590). A change inside the setup window is reported. Data that comes after
            # the clock edge is not: the flop keeps the old value and the output is wrong or missing. So both count.
            rows = re.findall(r"^OUT \d+ ([0-9a-fx]{8})", text, re.M)
            right = len(rows) >= FRAME and logits(rows[:FRAME]) == logits(expect[:FRAME])
            meta["first_hop_right"] = right
            meta["status"] = "control FAILED: first hop right, no violation" if right and not bad else \
                f"control: {len(bad)} violations, first hop {'right' if right else 'wrong or missing'}"
        save()
        if not delays_act:
            meta["status"] = "delays not in the simulation"
            save()
        if (bad if period == 40 else "FAILED" in meta["status"]) or not meta["annotation"] or not delays_act:
            raise SystemExit(f"{len(bad)} timing violations, delays {got} expected {want}, annotation {meta['annotation'][:2]}")
    if mode == "gate":
        # active: from the class of hop 1 to the class of the last hop, samples always available, results read as they come.
        # wait: core released and blocked on the next sample, bus quiet. Both in clock periods; the clock rises at 20 ns.
        a0, a1 = res["class_cycles"][1], res["class_cycles"][-1]
        w0 = res["marks"]["DONE"] + 500
        w1 = w0 + 1000
        script = ["proc dut_nets {} {", "  current_scope /tb_gls/dut", "  set nets [get_objects *]", "  set n [llength $nets]",
                  "  for {set i 0} {$i < $n} {incr i 1000} {log_saif [lrange $nets $i [expr {$i+999}]]}", "  puts \"DUT objects $n\"", "}",
                  f"run {a0*40} ns", "open_saif active.saif", "dut_nets", f"run {(a1-a0)*40} ns", "close_saif",
                  f"run {(w0-a1)*40} ns", "open_saif idle.saif", "dut_nets", f"run {(w1-w0)*40} ns", "close_saif", "run -all", "quit"]
        (work / "capture.tcl").write_text("\n".join(script) + "\n")
        (out / "capture.tcl").write_text("\n".join(script) + "\n")
        tool(work, "xsim", "gls", "-tclbatch", "capture.tcl", log="replay")
        again = check("replay")
        assert again == res, "the replay differs"
        text = net.read_text()
        meta["windows"] = dict(active=[a0, a1], active_hops=res["hops"]-2, idle=[w0, w1])
        meta["saif"] = {k: expand(work / f"{k}.saif", out / f"{k}.pins.saif.gz", text, c)
                        for k, c in (("active", a1-a0), ("idle", w1-w0))}
        meta["status"] = "captured"
        save()
        print(json.dumps(meta["saif"], indent=1))
print("PASS")
