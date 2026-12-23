"""H2T and the four P9 cores in the SoC on the FPGA of the PYNQ-Z2, out of context (no bitstream): python -B v2/p9/fpga_ooc.py <work> [name ...]
Same recipe for all, so the differences count. One receipt, class ROUTED-OOC. pass = routed without errors; timing is reported, met or not."""
import json
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import common

PERIOD, WORK, NAMES = 16.0, Path(sys.argv[1]).resolve(), sys.argv[2:] or ["h2t", "clic", "debug", "smode", "pipeline"]


def one(name):
    w = WORK / name
    shutil.rmtree(w, ignore_errors=True)
    w.mkdir(parents=True)
    files = [f for f in common.h2t_sources(None if name == "h2t" else common.P9 / name / "rtl") if f.name not in ("tb_soc.sv", "model.v")]
    files.append(common.V2 / "rtl/fpga/sky130_sram_fpga.sv")
    (w / "files.txt").write_text("\n".join(f.resolve().as_posix() for f in files) + "\n")
    p = subprocess.run([str(Path(common.h2t_run.run_soc.VIV) / "vivado.bat"), "-mode", "batch", "-nojournal", "-source", str(common.P9 / "fpga_ooc.tcl"),
                        "-tclargs", name, str(PERIOD), "files.txt"], cwd=w, capture_output=True, text=True, errors="replace")
    r = re.search(r"^RESULT \S+ (\S+) (\S+)", p.stdout, re.M)
    if not r:
        return name, {"error": p.stdout[-800:], "pass": False}, files
    util = (w / f"{name}.util").read_text()
    n = lambda k: float(re.search(rf"^\| {k}\s*\|\s*([\d.]+)", util, re.M)[1])
    bad = int(re.search(r"nets with routing errors\D*(\d+)", (w / f"{name}.route").read_text())[1])
    s, h = float(r[1]), float(r[2])
    return name, {"period_ns": PERIOD, "setup_slack_ns": s, "hold_slack_ns": h, "LUT": n("Slice LUTs"), "FF": n("Slice Registers"), "BRAM": n("Block RAM Tile"), "DSP": n("DSPs"),
                  "nets with routing errors": bad, "meets_62.5_MHz": s >= 0 and h >= 0, "pass": bad == 0}, files


with ThreadPoolExecutor(3) as pool:
    rows = list(pool.map(one, NAMES))
root = common.receipt("fpga_ooc", [f for r in rows for f in r[2]] + [Path(__file__), common.P9 / "fpga_ooc.tcl", common.P9 / "common.py"], "ROUTED-OOC")
for name, _, _ in rows:
    for ext in ("util", "timing", "route"):
        if (WORK / name / f"{name}.{ext}").exists():
            shutil.copy(WORK / name / f"{name}.{ext}", root)
res = {name: r for name, r, _ in rows}
ok = common.finish(root, res)
print(json.dumps(res, indent=1))
sys.exit(not ok)
