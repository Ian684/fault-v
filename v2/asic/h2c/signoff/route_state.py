"""Routed state of a locally repaired layout, so that prepare_post.py can start the sign-off chain from it.

route_state.py <implementation dir> <flow run, e.g. r97>   writes runs/h2c_<run>/state_out.json and route_state.json

The native router cannot re-open these layouts (DRT-1231: no access point for a few pins that cross its 48.3 um work blocks), so
route__drc_errors is not a detailed_route count here. It is the number of drt::check_drc markers beyond those of runs/h2c_r60, the
layout of ECO round 4: that round is 0 in the native router and 0 in the KLayout sign-off deck (so1), with the same 13 li1 markers.
The sign-off DRC of record stays the KLayout deck on the final GDS.
"""
import hashlib
import json
from pathlib import Path
import re
import sys

I, run = Path(sys.argv[1]).resolve(), sys.argv[2]
R = I / f"runs/h2c_{run}"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def markers(p):
    return sorted(re.sub(r"\s+", " ", m).strip() for m in p.read_text().split("violation type:")[1:])


ref = json.loads(next((I / "runs/h2_eco_r4").glob("*-openroad-detailedrouting/eco_result.json")).read_text())
assert ref["native_DRC"] == 0 and ref["antenna_nets"] == 0, ref
base, new = markers(I / "runs/h2c_r60/check.drc"), markers(R / "check.drc")
extra = [m for m in new if m not in base]
antenna = (R / "antenna.rpt").read_text().count("VIOLATED")
state = json.loads(next((I / "runs/h2_eco_r4").glob("*-openroad-detailedrouting/state_out.json")).read_text())
for key in ("def", "gds", "klayout_gds", "spef", "nl", "pnl", "sdf", "lib"):
    state.pop(key, None)
state["odb"] = f"/work/ppa/h2c/{I.name}/runs/h2c_{run}/edit.odb"
state["metrics"] = {**state.get("metrics", {}), "route__drc_errors": len(extra), "antenna__violating__nets": antenna,
                    "route__antenna_violation__count": antenna}
(R / "state_out.json").write_text(json.dumps(state, indent=2) + "\n")
record = dict(run=run, odb_sha256=sha(R / "edit.odb"), check_drc=dict(total=len(new), beyond_r60=len(extra), r60=len(base),
              layers=sorted({m.split()[-1] for m in new}), sha256=sha(R / "check.drc")), antenna_violations=antenna,
              reference="ECO round 4: native_DRC 0, KLayout 0 in so1", source="drt::check_drc, not detailed_route")
(R / "route_state.json").write_text(json.dumps(record, indent=2) + "\n")
print(json.dumps(record))
raise SystemExit(bool(extra or antenna))
