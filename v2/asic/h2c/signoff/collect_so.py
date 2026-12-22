"""Copy the evidence of one H2C sign-off out of WSL (run in WSL, after the verdict and the pvt, power and em scripts).
IMPL=h2c_wrap: the wrapper's, with its precheck and the equivalence of its final netlist (wrap/eqv/<so tag>).

python3 collect_so.py <so tag> <flow run> <out dir> [<gate-level run dir with power/>]   env GIT_COMMIT GIT_DIRTY from the caller
Reports up to 2 MB are copied, the setup and hold path reports of the three RC corners gzipped, everything else is listed with its SHA-256.
"""
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys

tag, run, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
gate = Path(sys.argv[4]) if len(sys.argv) > 4 else None
impl = os.environ.get("IMPL", "h2c_c4j")
wrap, I = impl == "h2c_wrap", Path.home()/"fv2_asic/ppa/h2c"/impl
S, TOP = I/"signoff"/tag, "user_project_wrapper" if wrap else "fault_v_h2c_top"
frozen = f"inputs/{tag}_frozen.odb" if wrap else f"inputs/{impl}_{tag}_frozen.odb"
out.mkdir(parents=True)


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def put(src, dst, pack=False, must=True):
    if not src.exists():
        assert not must, src
        return
    dst = out/dst
    dst.parent.mkdir(parents=True, exist_ok=True)
    if pack:
        with open(src, "rb") as a, open(str(dst)+".gz", "wb") as b, gzip.GzipFile(filename="", fileobj=b, mode="wb", mtime=0) as z:
            shutil.copyfileobj(a, z)
    else:
        assert src.stat().st_size < 2 << 20, src
        shutil.copyfile(src, dst)


put(S/"verdict.json", "verdict.json")
put(I/f"signoff/logs/{tag}_chain.log", "chain.log")
for k in ("", "_sta", "_ir", "_lvs", "_lvs_bad"):
    put(S/f"runs/{tag}{k}/final/metrics.json", f"metrics/{tag}{k}.json")
sta = S/f"runs/{tag}_sta/1-openroad-staprepnr"
put(sta/"summary.rpt", "sta/summary.rpt")
for c in ("nom", "min", "max"):
    d = sta/f"{c}_tt_025C_1v80"
    put(d/"checks.rpt", f"sta/{c}_checks.rpt")
    put(d/"max.rpt", f"sta/{c}_setup.rpt", pack=True)
    put(d/"min.rpt", f"sta/{c}_hold.rpt", pack=True)
put(S/f"runs/{tag}_ir/1-openroad-irdropreport/irdrop.rpt", "ir/irdrop.rpt")
for p in sorted((S/"sdc").iterdir()):
    put(p, f"sdc/{p.name}")
for p in sorted((S/"fill/reports").iterdir()):
    put(p, f"fill/{p.name}", pack=p.suffix == ".rdb")
put(S/"fill/chain.log", "fill/chain.log")
put(S/"pvt/pvt.log", "pvt/pvt.log", must=False)
put(S/"pvt/ocv5.txt", "pvt/ocv5.txt", must=False)
put(S/"power/power.log", "power/power.log", must=False)
if gate:
    for p in sorted((gate/"power").glob("*.log")):
        put(p, f"power/saif/{p.name}")
for e in ("em", "em_saif"):
    for n in ("em.log", "em_screen.json", "inputs.txt", "pdn_geometry.txt"):
        put(S/e/n, f"{e}/{n}", must=False)
if wrap:
    put(I/f"inputs/{tag}_route_state.json", "route_state.json")
    put(I.parent/f"wrap/eqv/{tag}/equiv.json", "equiv.json")
    for p in sorted((S/"precheck").rglob("*")):
        q = p.relative_to(S/"precheck")
        if p.is_file() and q.parts[0] not in ("project", "bin", "caravel") and p.suffix != ".gds":
            put(p, f"precheck/{q}")
F = S/f"runs/{tag}/final"
large = [I/frozen, F/f"gds/{TOP}.gds", F/f"nl/{TOP}.nl.v", F/f"pnl/{TOP}.pnl.v", F/f"def/{TOP}.def", F/f"odb/{TOP}.odb",
         *(F/f"spef/{c}/{TOP}.{c}.spef" for c in ("nom", "min", "max")), S/"fill/final_fill/filled.gds.gz", S/"fill/reports/fill_beol.rdb",
         *(S/e/n for e in ("em", "em_saif") for n in ("em-VPWR.rpt", "em-VGND.rpt", "em-vccd1.rpt", "em-vssd1.rpt"))]
(out/"large_artifacts.sha256").write_text("".join(f"{sha(p)}  {p.relative_to(I)}\n" for p in large if p.exists()))
v = json.loads((S/"verdict.json").read_text())
m = lambda k: json.loads((S/f"runs/{tag}{k}/final/metrics.json").read_text())
t = m("_sta")
meta = dict(name=f"{impl}_{tag}", evidence_class="ROUTED (ASIC sign-off, sky130A, LibreLane/OpenROAD/KLayout/Magic/Netgen; no silicon)",
            commit=os.environ.get("GIT_COMMIT"), dirty=(os.environ.get("GIT_DIRTY") or "").splitlines(),
            command=f"wrapper/signoff.sh {run} <frame run> {tag} <core so tag>" if wrap else f"h2c_signoff.sh {run} {tag}", impl=impl,
            flow_run=f"wrap/{run}" if wrap else f"runs/h2c_{run}", input_odb=frozen, input_odb_sha256=sha(I/frozen),
            wsl_root=f"~/fv2_asic/ppa/h2c/{impl}/signoff/{tag}", verdict=v["verdict"],
            failed_checks={k: c for k, c in v["checks"].items() if not c["pass"]},
            results=dict(clock_ns=40, setup_ws_ns={c: t.get(f"timing__setup__ws__corner:{c}_tt_025C_1v80") for c in ("nom", "min", "max")},
                         hold_ws_ns={c: t.get(f"timing__hold__ws__corner:{c}_tt_025C_1v80") for c in ("nom", "min", "max")},
                         max_slew_violations=t["design__max_slew_violation__count"], max_cap_violations=t["design__max_cap_violation__count"],
                         klayout_drc=m("").get("klayout__drc_error__count"), antenna_nets=m("").get("antenna__violating__nets"),
                         lvs_errors=m("_lvs")["design__lvs_error__count"], lvs_control_errors=m("_lvs_bad")["design__lvs_error__count"],
                         ir_drop_worst_v=m("_ir")["ir__drop__worst"]))
meta["files"] = {p.relative_to(out).as_posix(): sha(p) for p in sorted(out.rglob("*")) if p.is_file()}
(out/"meta.json").write_text(json.dumps(meta, indent=2)+"\n")
print(json.dumps({k: x for k, x in meta.items() if k not in ("files", "dirty")}, indent=1))
print(len(meta["files"]), "files", sum(p.stat().st_size for p in out.rglob("*") if p.is_file())//1024, "KB")
