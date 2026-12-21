"""Run inside the pinned LibreLane image in a fresh /job."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import time

start = time.monotonic()
case = sys.argv[1]
kind = case.split("_")[0]
design = Path("/work/design_h2")
step = design / "runs/s1/06-yosys-synthesis"
config = step / "config.json"
cfg = json.loads(config.read_text())
files = cfg["VERILOG_FILES"]
lib = Path(cfg["PDK_ROOT"]) / "sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
s1 = step / "fault_v_asic_top.nl.v"
so2 = Path("/work/ppa/h2/p860x590k5r/signoff/so2/runs/so2/final/nl/fault_v_asic_top.nl.v")
manifest = design / "source_identity_s1.sha256"
inputs = {str(p): hashlib.sha256(p.read_bytes()).hexdigest()
          for p in [config, manifest, lib, s1, so2, *map(Path, files)]}
Path("inputs.json").write_text(json.dumps(inputs, indent=2))
identity = {}
for line in manifest.read_text().splitlines():
    sha, path = line.split()
    identity[str(design / path)] = sha
assert len(files) == 32 and all(identity[f] == inputs[f] for f in files)
assert inputs[str(config)] == "9e450654285b5de16736704e0e42996eebfaae87215fee38100697a6ef8a2230"
assert inputs[str(lib)] == "8e78e14442062dba34d414fca6490b2f6b96038d4510d1438ca44fee31487135"
assert inputs[str(s1)] == "dc2ab44da7565bd1b60c5c2bc8c0e4c084214f26c530e48b38e83451aed28ffa"
assert inputs[str(so2)] == "da1173e0ee49f369bce04445b8b6a7a19ff5c80cef998ef4dd7ce0bee63d4c0c"
gold = s1.read_text()
physical = re.compile(r"^ sky130_fd_sc_hd__(decap_(?:3|4|6|8|12)|fill_[12]|tapvpwrvgnd_1|diode_2) .*?;\s*$", re.M)
raw = so2.read_text()
counts = Counter(physical.findall(raw))
Path("counts.json").write_text(json.dumps(counts))
route = physical.sub("", raw)


def flops(net):
    return sorted(re.findall(r"sky130_fd_sc_hd__(dfxtp|dfstp)_\d+ (\w+) ", net))


assert len(flops(gold)) == 7292 and flops(gold) == flops(route)
if case in ("rtl_bad", "state_bad"):
    assert gold.count(".D(_004519_)") == 1
    gold = gold.replace(".D(_004519_)", ".D(1'b1)")
if case == "route_bad":
    old = "clkdlybuf4s25_1 output5 (.A(net7968),\n    .X(boot_error))"
    assert route.count(old) == 1
    route = route.replace(old, "inv_1 output5 (.A(net7968),\n    .Y(boot_error))")
Path("s1.v").write_text(gold)
Path("so2.v").write_text(route)
template = Path(kind + ".eqy").read_text()
target = "boot_error"
if kind == "state":
    from state import build
    target = build(Path("rtl.eqy").read_text().replace("@FILES@", " ".join(files)).replace("@LIB@", str(lib)))
    # Keep the control bit independent of unrelated next-state functions.
    groups = [f"group next{i:02d}*" for i in range(73) if not target.startswith(f"next{i:02d}")]
    template = template.replace("@GROUPS@", "\n".join(groups))
Path("check.eqy").write_text(template.replace("@FILES@", " ".join(files)).replace("@LIB@", str(lib)))
with open("setup.log", "w") as log:
    subprocess.run(["eqy", "-m", "check.eqy"], stdout=log, stderr=subprocess.STDOUT, check=True)
print("setup", time.monotonic() - start)
setup = time.monotonic() - start
work = Path("check")


def ids(filename):
    return {row.split()[1] for row in (work / filename).read_text().splitlines()
            if row.startswith("fault_v_asic_top ") and row.split()[1] != "."}


a, b = ids("gold.ids"), ids("gate_recoded.ids")
matched = ids("matched.ids")
parts = [row.split()[1] for row in (work / "partition.list").read_text().splitlines()]
assert parts and len(parts) == len(set(parts)) and matched == a & b
outputs = {line.split()[1] for line in (work / "gold.ids").read_text().splitlines()
           if line.startswith("fault_v_asic_top ") and " P=O" in line}
covered = {re.sub(r"\[[0-9:]+\]$", "", bit)
           for row in (work / "partition.list").read_text().splitlines()
           for bit in row.split(" : ")[1].split()}
assert outputs <= covered, outputs - covered
if kind != "rtl":
    assert a == b
    if kind == "state":
        assert all(f"next{i:04d}" in outputs for i in range(7292))
        assert f"fault_v_asic_top.{target}" in parts
    else:
        for family, name in flops(gold):
            pins = ["CLK", "D", "SET_B"] if family == "dfstp" else ["CLK", "D"]
            assert all(f"{name}.{pin}" in outputs for pin in pins)
print("partitions", len(parts))
if case.endswith("_bad"):
    parts = [row.split()[1] for row in (work / "partition.list").read_text().splitlines()
             if target + "[0]" in row.split()]
    assert len(parts) == 1


# The image lacks make and awk. Execute the EQY-generated jobs directly.
def prove(part):
    base = work / "strategies" / part
    if kind == "route":
        sat = base / "sat"
        try:
            with (sat / "console").open("w") as log:
                subprocess.run(["yosys", "-ql", "run.log", "run.ys"], cwd=sat, timeout=60,
                               stdout=log, stderr=subprocess.STDOUT, check=True)
            output = (sat / "run.log").read_text()
            if "Induction step proven: SUCCESS!" in output:
                return "SAT_PASS"
            if "model found for base case: FAIL!" in output:
                return "SAT_FAIL"
        except subprocess.TimeoutExpired:
            pass
    sby = base / "sby"
    with (sby / "console").open("w") as log:
        subprocess.run(["sby", part + ".sby"], cwd=sby, stdout=log, stderr=subprocess.STDOUT)
    status = sby / part / "status"
    return "SBY_" + (status.read_text().split()[0] if status.exists() else "ERROR")


results = {}
with ThreadPoolExecutor(8) as pool:
    for part, status in zip(parts, pool.map(prove, parts)):
        print(part, status)
        results[part] = status
summary = dict(seconds=time.monotonic()-start, setup=setup, matched=len(matched),
               gold_unmatched=len(a-b), gate_unmatched=len(b-a),
               counts=Counter(results.values()), partitions=results)
Path("summary.json").write_text(json.dumps(summary, indent=2))
print(summary["counts"])
expected = "_FAIL" if case.endswith("_bad") else "_PASS"
sys.exit(0 if all(s.endswith(expected) for s in results.values()) else 2)
