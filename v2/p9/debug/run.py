"""Debug variant of H2T: python -B v2/p9/debug/run.py    all checks and one receipt (about 8 minutes).
Before: python -B v2/p9/regress.py debug   (the H2T suites, about 25 minutes; its result is part of the receipt)."""
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import common  # noqa: E402

V2, HOME = common.V2, "/home/anton/fv2_p9"
UNC, TOOLS = Path("//wsl.localhost/Ubuntu-D" + HOME), "/home/anton/fv2_tools"
OPENOCD, GDB = TOOLS + "/p9_openocd/xpack-openocd-0.12.0-7/bin/openocd", TOOLS + "/p9_gdb/usr/bin/gdb-multiarch"
src = UNC / "debug_src"
shutil.rmtree(src, ignore_errors=True)
common.verilator_copy(common.h2t_sources(), src / "h2t")
variant = common.h2t_sources(HERE / "rtl")
common.verilator_copy(variant, src / "debug")
common.verilator_copy([f for f in variant if f.name not in ("tb_soc.sv", "model.v")] + [V2 / "rtl/fpga/sky130_sram_fpga.sv"], src / "chip")
p = common.wsl(HERE / "all.sh", common.wslpath(V2), HOME + "/debug_src", HOME + "/debug_run", OPENOCD, GDB, timeout=1800)
if "ALL_DONE" not in p.stdout:
    sys.exit(p.stdout[-3000:] + p.stderr[-3000:])
W = UNC / "debug_run"


def load(name):
    return json.loads((W / name).read_text())


halts = [json.loads(f.read_text()) for f in sorted(W.glob("halts*.json"))]
total = {k: sum(h[k] for h in halts) for k in halts[0] if isinstance(halts[0][k], int)}
states = {}
for h in halts:
    for k, v in h["states"].items():
        states[k] = states.get(k, 0) + v
STATES = "FETCH DECODE ALU_EXEC ALU_WB ADDR_EXEC MEM_CHECK LOAD_WAIT LOAD_WB STORE_WAIT BR_EXEC BR_COMMIT JUMP_EXEC JUMP_COMMIT FENCE_COMMIT CUSTOM_START CUSTOM_WAIT CUSTOM_COMMIT CUSTOM_ACC_READ MUL_A MUL_B MUL_C".split()
missing = [s for s in STATES if not states.get(s) and not states.get(s + "+pending")]
errors = [h["error"] for h in halts if h["error"]]
directed = [json.loads(v) for v in (W / "directed.jsonl").read_text().splitlines()]
gdb = {f"half_period_{h}": load(f"gdb{h}/session.json") for h in (1, 2, 5)}
NOTHING_THERE = "0xfffffffc"                      # GDB looks at the word below address 0 for a caller of _start
strange = [e for g in gdb.values() for e in g["openocd_errors"] if NOTHING_THERE not in e and "progbuf=failed, sysbus=failed" not in e]
regress = json.loads((HERE / "work_regress.json").read_text())
synth = [json.loads(v) for v in (W / "synth.txt").read_text().splitlines()]
area = {v["core"]: v for v in synth}
res = dict(
    halts=total | {"runs": len(halts), "state at the halt request": states, "states never hit": missing, "errors": errors[:5],
                   "pass": len(halts) == 48 and not errors and not missing},          # HALTED: directed test halt_state_of_h2t
    directed={"tests": directed, "pass": len(directed) == 21 and all(v["pass"] for v in directed)},
    gdb_through_openocd=gdb | {"other errors of OpenOCD": strange, "pass": not strange and all(g["checks"] == g["passed"] == 72 for g in gdb.values())},
    unused_equals_h2t=load("same.json") | {"what": "every retirement, trap, value and cycle number; programs that do not touch CSR 0x7a0 and 0x7c1"},
    h2t_suites={"suites": regress, "pass": len(regress) == 16 and all(v["pass"] for v in regress.values())},
    broken_copies=load("mut/mutants.json"),
    synthesis={"parts": area, "added_area_core": area["debug"]["area_um2"] / area["h2t"]["area_um2"] - 1,
               "added_area_core_module_jtag": (area["debug"]["area_um2"] + area["module"]["area_um2"] + area["jtag"]["area_um2"]) / area["h2t"]["area_um2"] - 1,
               "pass": min(area[k]["slack_ns"] for k in ("h2t", "debug", "module")) > 0},
    tools={"openocd": "xpack-openocd 0.12.0-7, unmodified", "gdb": "gdb-multiarch 15.1 (Ubuntu), unmodified"})
inputs = [*(f for d in (HERE, HERE / "rtl", HERE / "bench", HERE / "gdb", HERE.parent / "cosim", HERE.parent) for f in d.iterdir() if f.is_file() and f.suffix != ".json"),
          *common.h2t_sources()]
root = common.receipt("debug", inputs, "SIM and SYNTH")
for f in ("directed.jsonl", "same.json", "synth.txt", "mutants.txt", "gdb2/session.txt", "gdb2/openocd.log"):
    shutil.copy(W / f, root / Path(f).name)
ok = common.finish(root, res)
print(json.dumps({k: v.get("pass") for k, v in res.items() if isinstance(v, dict)}, indent=1))
sys.exit(not ok)
