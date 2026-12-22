"""Implementation directory of user_project_wrapper for the sign-off chain (prepare_post.py expects config_route.json and a routed state).

prepare_signoff.py <core implementation dir> <wrapper runs dir> <wrapper run> <its frame run> <out implementation dir> <tag>
The configuration is the core's, with the Caravel frame, pins and supplies. The routed state counts, as route_state.py does for the
core, the drt::check_drc markers beyond those of the frame (the moved core, whose KLayout sign-off DRC is 0) and the antenna violations.
"""
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys

core, runs, run, base, out, tag = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4], Path(sys.argv[5]), sys.argv[6]
R, DX, DY = runs/run, 8.28, 6.8  # assemble.py


def sha(p):
    with open(p, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def markers(p):
    return sorted(re.sub(r"\s+", " ", m).strip() for m in p.read_text().split("violation type:")[1:])


frame, new = markers(runs/base/"frame/check.drc"), markers(R/"check.drc")
extra = [m for m in new if m not in frame]
antenna = (R/"antenna.rpt").read_text().count("VIOLATED")
cfg = json.loads((core/"config_route.json").read_text())
for macro in cfg["MACROS"].values():
    for inst in macro["instances"].values():
        inst["location"] = [round(inst["location"][0]+DX, 3), round(inst["location"][1]+DY, 3)]
cfg.update(DESIGN_NAME="user_project_wrapper", CLOCK_PORT="wb_clk_i", DIE_AREA=[0, 0, 2920, 3520], VDD_NETS=["vccd1"], GND_NETS=["vssd1"],
           CORE_AREA=[round(v+d, 3) for v, d in zip(cfg["CORE_AREA"], (DX, DY, DX, DY))],
           PDN_MACRO_CONNECTIONS=["u_soc.*u_sram vccd1 vssd1 vccd1 vssd1"])
(out/"inputs").mkdir(parents=True, exist_ok=True)
(out/"config_route.json").write_text(json.dumps(cfg, indent=2)+"\n")
odb = out/f"inputs/{tag}_frozen.odb"
assert not odb.exists(), odb
shutil.copyfile(R/"edit.odb", odb)
state = json.loads((core/"state_route.json").read_text())
for key in ("def", "gds", "klayout_gds", "spef", "nl", "pnl", "sdf", "lib"):
    state.pop(key, None)
state["odb"] = f"/work/ppa/h2c/{out.name}/inputs/{odb.name}"
state["metrics"] = {"route__drc_errors": len(extra), "antenna__violating__nets": antenna, "route__antenna_violation__count": antenna}
(out/f"inputs/{tag}_state.json").write_text(json.dumps(state, indent=2)+"\n")
record = dict(run=run, frame=base, odb_sha256=sha(odb), check_drc=dict(total=len(new), frame=len(frame), beyond_frame=len(extra)),
              antenna_violations=antenna, source="drt::check_drc, not detailed_route")
(out/f"inputs/{tag}_route_state.json").write_text(json.dumps(record, indent=2)+"\n")
print(json.dumps(record))
raise SystemExit(bool(extra or antenna))
