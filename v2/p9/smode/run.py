"""S-mode variant of H2T: python -B v2/p9/smode/run.py    all checks and one receipt (about 10 minutes).
Before: python -B v2/p9/regress.py smode   (the H2T suites, about 12 minutes; its result is part of the receipt)."""
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import common  # noqa: E402

V2, HOME = common.V2, "/home/anton/fv2_p9"
UNC = Path("//wsl.localhost/Ubuntu-D" + HOME)
SUITE, SPIKE = "/home/anton/fv2_tools/src/riscv-arch-test", "/mnt/e/Codex/fault-v-ecosystem/.tooling/spike-build-lf/spike"
src = UNC / "smode_src"
shutil.rmtree(src, ignore_errors=True)
common.verilator_copy(common.h2t_sources(), src / "h2t")
common.verilator_copy(common.h2t_sources(HERE / "rtl"), src / "smode")
p = common.wsl(HERE / "all.sh", common.wslpath(V2), HOME + "/smode_src", HOME + "/smode_run", SUITE, SPIKE, timeout=2400)
if "ALL_DONE" not in p.stdout:
    sys.exit(p.stdout[-3000:] + p.stderr[-3000:])
W = UNC / "smode_run"


def load(name):
    return json.loads((W / name).read_text())


regress = json.loads((HERE / "work_regress.json").read_text())
area = {v["core"]: v for v in map(json.loads, (W / "synth.txt").read_text().splitlines())}
random, arch = load("random.json"), load("arch/arch.json")
# what the random programs must have done at least once: every cause from every mode it can come from, to both handlers, and all kinds of pages
need = [f"exception {c} from {m}" for c in (0, 1, 2, 3, 4, 5, 6, 7, 12, 13, 15) for m in ("S", "U", "S to S", "U to S")]
need += ["exception 9 from S", "exception 9 from S to S", "exception 8 from U", "exception 8 from U to S"]
need += [f"exception {c} from M" for c in (0, 1, 2, 3, 4, 5, 6, 7, 11, 13, 15)] + [f"interrupt {i} from {m}" for i in (1, 5, 9) for m in ("M", "S", "U", "S to S", "U to S")]
need += [f"{k} {m} {p}" for k in ("page", "megapage") for m in "SU" for p in (1, 2, 4)] + ["sret to S", "sret to U", "sfence.vma"]
random["never seen"] = [n for n in need if not random["seen"].get(n)]
random["pass"] = random["pass"] and not random["never seen"]
res = dict(random=random, model_on_h2t=load("h2t.json"), directed=load("directed.json"), arch_tests=arch,
           off_equals_h2t=load("same.json") | {"what": "traces of the programs that do not touch CSR 0x7c1: every retirement, trap, value and cycle number"},
           h2t_suites={"suites": regress, "pass": len(regress) == 16 and all(v["pass"] for v in regress.values())},
           broken_copies=load("mut/mutants.json"),
           synthesis={"cores": area, "added_area": area["smode"]["area_um2"] / area["h2t"]["area_um2"] - 1, "pass": all(v["slack_ns"] > 0 for v in area.values())})
inputs = [*(f for d in (HERE, HERE / "rtl", HERE / "arch", HERE.parent / "cosim", HERE.parent) for f in d.iterdir() if f.is_file() and f.suffix != ".json"), *common.h2t_sources()]
root = common.receipt("smode", inputs, "SIM and SYNTH")
for f in ("h2t.json", "random.json", "same.json", "synth.txt", "mutants.txt", "arch/arch.json"):
    shutil.copy(W / f, root / Path(f).name)
ok = common.finish(root, res)
print(json.dumps({k: v.get("pass") for k, v in res.items() if isinstance(v, dict)}, indent=1))
sys.exit(not ok)
