"""CLIC variant of H2T: python -B v2/p9/clic/run.py    all checks and one receipt (about 5 minutes).
Before: python -B v2/p9/regress.py clic   (the H2T suites, about 25 minutes; its result is part of the receipt)."""
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import common  # noqa: E402

V2, HOME = common.V2, "/home/anton/fv2_p9"
UNC = Path("//wsl.localhost/Ubuntu-D" + HOME)
src = UNC / "clic_src"
shutil.rmtree(src, ignore_errors=True)
common.verilator_copy(common.h2t_sources(), src / "h2t")
common.verilator_copy(common.h2t_sources(HERE / "rtl"), src / "clic")
p = common.wsl(HERE / "all.sh", common.wslpath(V2), HOME + "/clic_src", HOME + "/clic_run", timeout=1800)
if "ALL_DONE" not in p.stdout:
    sys.exit(p.stdout[-3000:] + p.stderr[-3000:])
W = UNC / "clic_run"


def load(name):
    return json.loads((W / name).read_text())


regress = json.loads((HERE / "work_regress.json").read_text())
synth = [json.loads(v) for v in (W / "synth.txt").read_text().splitlines()]
area = {v["core"]: v for v in synth}
res = dict(
    random=load("random.json"),
    model_on_h2t=load("h2t.json"),
    directed=load("directed.json"),
    off_equals_h2t=load("same.json") | {"what": "traces of the programs that do not touch CSR 0x7c1: every retirement, trap, value and cycle number"},
    h2t_suites={"suites": regress, "pass": len(regress) == 16 and all(v["pass"] for v in regress.values())},
    broken_copies=load("mut/mutants.json"),
    latency=load("lat/latency.json"),
    synthesis={"cores": area, "added_area": area["clic"]["area_um2"] / area["h2t"]["area_um2"] - 1, "pass": min(v["slack_ns"] for v in synth) > 0})
inputs = [*(f for d in (HERE, HERE / "rtl", HERE.parent / "cosim", HERE.parent) for f in d.iterdir() if f.is_file() and f.suffix != ".json"), *common.h2t_sources()]
root = common.receipt("clic", inputs, "SIM and SYNTH")
for f in ("random.json", "same.json", "h2t.json", "synth.txt"):
    shutil.copy(W / f, root / f)
ok = common.finish(root, res)
print(json.dumps({k: v.get("pass") for k, v in res.items() if isinstance(v, dict)}, indent=1))
sys.exit(not ok)
