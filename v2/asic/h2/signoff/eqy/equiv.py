"""RTL -> post-synthesis (s1) equivalence with Yosys equiv_make / equiv_simple / equiv_induct.

Run inside the pinned LibreLane image in a fresh /job (launch.sh, cases equiv_<case>).
Cases: rtl / rtl_bad (RTL -> s1; control: boot_error flop D tied high in s1) and h2d / h2d_bad (s1 -> H2D scan netlist in
functional mode: scan_enable_0 = 0, scan_in_* = 0, scan_out_* left open; control: scan_enable_0 = 1).
Method: both sides are flattened; the 18 SRAM macros are turned into top-level ports with `expose -evert` (inputs of the
macro become outputs of the design, so every SRAM input is compared; SRAM outputs become shared free inputs). Asynchronous
set/reset flops are converted with async2sync on both sides. equiv_make pairs nets of the same name (flops keep their RTL
names in the s1 netlist), equiv_simple -seq proves cones up to N cycles back, equiv_induct proves the remaining $equiv
cells together by induction (all matched equalities are the induction hypothesis, so unreachable states that break the
pairs are excluded). equiv_status lists every unproven $equiv. Nothing is waived: an unproven cell stays unproven.
"""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import time

start = time.monotonic()
case = sys.argv[1]
assert case in ("rtl", "rtl_bad", "h2d", "h2d_bad")
design = Path("/work/design_h2")
step = design / "runs/s1/06-yosys-synthesis"
cfg = json.loads((step / "config.json").read_text())
files = cfg["VERILOG_FILES"]
lib = Path(cfg["PDK_ROOT"]) / "sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
s1 = step / "fault_v_asic_top.nl.v"
bb = design / "macros/blackbox.v"
h2d = Path("/work/ppa/h2d/scan_8/h2d_scan.nl.v")
inputs = {str(p): hashlib.sha256(p.read_bytes()).hexdigest()
          for p in [step / "config.json", lib, s1, bb, *map(Path, files), *([h2d] if case.startswith("h2d") else [])]}
assert inputs[str(s1)] == "dc2ab44da7565bd1b60c5c2bc8c0e4c084214f26c530e48b38e83451aed28ffa"
assert inputs[str(lib)] == "8e78e14442062dba34d414fca6490b2f6b96038d4510d1438ca44fee31487135"
Path("inputs.json").write_text(json.dumps(inputs, indent=2))
gate = s1.read_text()
if case == "rtl_bad":                     # negative control: boot_error flop D tied high
    assert gate.count(".D(_004519_)") == 1
    gate = gate.replace(".D(_004519_)", ".D(1'b1)")
Path("s1.v").write_text(gate)
if case.startswith("h2d"):
    net = h2d.read_text()
    ports = sorted(set(re.findall(r"^ (?:input|output) (scan_\w+);", net, re.M)))
    assert len(ports) == 17, ports
    tie = "1'b1" if case == "h2d_bad" else "1'b0"
    for p in ports:
        net = re.sub(rf"^ (input|output) {p};", f" wire {p};", net, count=1, flags=re.M)
        net, n = re.subn(rf"^\s+{p}(,\n|\);)", lambda m: ");" if m[1] == ");" else "", net, count=1, flags=re.M)
        assert n == 1, p
    net = net.replace(" wire scan_enable_0;", f" wire scan_enable_0 = {tie};", 1)
    for i in range(8):
        net = net.replace(f" wire scan_in_{i};", f" wire scan_in_{i} = 1'b0;", 1)
    net = re.sub(r"\(boot_error,\n(.*?)\);", lambda m: "(boot_error,\n" + m[1].rstrip().rstrip(",") + ");", net, count=1, flags=re.S)
    Path("h2d.v").write_text(net)
slang = next(Path("/nix/store").glob("*-yosys-slang/share/yosys/plugins/slang.so"))
seq = 5
def gate_read(netfile, name):
    return f"""
read_liberty -ignore_miss_func -ignore_miss_dir {lib}
read_verilog {bb} {netfile}
hierarchy -check -top fault_v_asic_top
select -assert-count 18 t:sky130_sram*
expose -evert t:sky130_sram*
flatten
async2sync
opt_clean
rename fault_v_asic_top {name}
"""


gold_read = f"""
plugin -i {slang}
read_slang --top fault_v_asic_top -DPDK_sky130A -DSCL_sky130_fd_sc_hd -D__librelane__ -D__pnr__ {' '.join(files)}
synth -flatten -noabc -top fault_v_asic_top
select -assert-count 18 t:sky130_sram*
expose -evert t:sky130_sram*
splitnets
async2sync
opt_clean
rename fault_v_asic_top gold
"""
if case.startswith("h2d"):
    gold_read = gate_read("s1.v", "gold")
ys = gold_read + "design -stash gold\n" + gate_read("h2d.v" if case.startswith("h2d") else "s1.v", "gate") + f"""
design -copy-from gold -as gold gold
equiv_make gold gate equiv
hierarchy -top equiv
opt_clean
tee -o status_make.txt equiv_status
equiv_simple -seq {seq}
tee -o status_simple.txt equiv_status
equiv_induct -seq {seq}
tee -o status_final.txt equiv_status
"""
Path("equiv.ys").write_text(ys)
with open("yosys.log", "w") as log:
    rc = subprocess.run(["yosys", "-q", "-l", "yosys_full.log", "equiv.ys"], stdout=log, stderr=subprocess.STDOUT).returncode


def counts(name):
    p = Path(name)
    if not p.exists():
        return None
    t = p.read_text()
    m = re.search(r"Found (\d+) \$equiv cells in equiv:\s+Of those cells (\d+) are proven and (\d+) are unproven", t)
    return dict(total=int(m[1]), proven=int(m[2]), unproven=int(m[3])) if m else dict(raw=t[-400:])


summary = dict(case=case, rc=rc, seq=seq, seconds=time.monotonic() - start,
               make=counts("status_make.txt"), simple=counts("status_simple.txt"), final=counts("status_final.txt"))
unproven = []
if Path("status_final.txt").exists():
    unproven = re.findall(r"Unproven \$equiv \S+: (\S+) (\S+)", Path("status_final.txt").read_text())
summary["unproven_sample"] = unproven[:200]
summary["boot_error_unproven"] = any("boot_error" in a or "boot_error" in b for a, b in unproven)
Path("summary.json").write_text(json.dumps(summary, indent=1))
print(json.dumps({k: v for k, v in summary.items() if k != "unproven_sample"}))
