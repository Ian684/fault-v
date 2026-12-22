"""collect.py <finished run dir of run_atpg.sh> <evidence run dir>: results, logs and hashes of one ATPG run. Env GIT_COMMIT, GIT_DIRTY."""
import hashlib
import json
import os
import pathlib
import re
import shutil
import sys
import time

src, out = map(pathlib.Path, sys.argv[1:3])
out.mkdir(parents=True)
result, cases = {}, sorted(p.name.removesuffix(".verilog.log") for p in src.glob("*.verilog.log"))
for c in cases:
    log, info = (src/f"{c}.log").read_text(), json.loads((src/f"{c}.json").read_text())
    m = re.search(r"([\d.]+)s RESULT faults (\d+) detected (\d+) untestable (\d+) \((\d+) without a path to an observed net\) aborted (\d+) "
                  r"fault_coverage ([\d.]+) % test_coverage ([\d.]+) %", log)
    classes = int(re.search(r"classes (\d+)", log)[1])
    stored, lost, wrong = map(int, re.search(r"stored (\d+) patterns; simulated again: (\d+) lost, (\d+) untestable", log).groups())
    v = (src/f"{c}.verilog.log").read_text().splitlines()[-1]
    faults, d, r, cut, a = map(int, m.groups()[1:6])
    assert d+r+a == faults == info["faults"] and not lost and not wrong
    result[c] = dict(ram_outputs="free, inputs observed" if info["ram"] == "open" else "unknown, inputs not observed", netlist=info["netlist"],
                     faults=faults, equivalence_classes=classes, detected=d, untestable=r, untestable_without_path_to_observed_net=cut, aborted=a,
                     fault_coverage_percent=float(m[7]), test_coverage_percent=float(m[8]), patterns=stored, seconds=float(m[1]),
                     left_out_faults=info["left_out_faults"], flops=info["flops"], logic_cells=info["logic_cells"], sram_macros=info["macros"], verilog_cross_check=v)
    for f in (f"{c}.log", f"{c}.verilog.log", f"{c}.net.log"):
        shutil.copyfile(src/f, out/f)
for f in ("selftest.log", "cells.log", "SHA256SUMS"):
    shutil.copyfile(src/f, out/f)
checks = (out/"selftest.log").read_text()+(out/"cells.log").read_text()+"".join(r["verilog_cross_check"]+"\n" for r in result.values())
ok = "FAIL" not in checks and checks.count("PASS") == 2+len(cases)
(out/"results.json").write_text(json.dumps(result, indent=1)+"\n")
sums = dict(reversed(line.split(None, 1)) for line in (out/"SHA256SUMS").read_text().splitlines())
here = pathlib.Path(__file__).parent
same = {f: hashlib.sha256((here/f).read_bytes()).hexdigest() == sums[f"src/{f}"] for f in ("atpg.cpp", "net.py", "selftest.py", "check_verilog.py", "run_atpg.sh")}
assert all(same.values()), same
meta = dict(run=out.name, evidence="SIM + SAT (stuck-at faults on the synthesized scan netlist; not routed, no timing, no silicon)",
            utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), commit=os.environ["GIT_COMMIT"], dirty=os.environ["GIT_DIRTY"],
            command=f"bash v2/asic/h2d/atpg/run_atpg.sh {src.name}", checks_pass=ok, wsl_dir=str(src), sources={f: sums[f"src/{f}"] for f in same})
(out/"meta.json").write_text(json.dumps(meta, indent=1)+"\n")
print(json.dumps(result, indent=1), "\nCHECKS", "PASS" if ok else "FAIL", out)
raise SystemExit(not ok)
