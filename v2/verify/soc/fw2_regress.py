"""Regression to run after a change of runtime/fw2/fv2_main.c (SIM, about 6 minutes). Every hop is compared with the oracle by the called tests.

  python fw2_regress.py [group|mutant,...]      writes evidence/runs/fw2_regress_<utc>_<id>/, exit code 0 when every test ends as it must

Groups, nine simulations at a time:
  whole  fw2_long.py, every case (the sample counter over its whole range, firmware built for the PC, no RTL)
  wrap   wrap32.py, every case (the points where that counter goes back, on the RTL, ADR-0038)
  soc    the FAST_GAP runs of G7 (E35) and G8 (board testbench) with their settings, cycles per hop next to the archived ones
  h2t    the same build on the H2T core
  mut    the ten negative controls of G7 (E34) and their control run
  fv2c   the compiler tests
"""
import hashlib
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from uuid import uuid4

import run_mutants_g7 as g7
import run_soc
import wrap32

HERE, V2, PY = run_soc.HERE, run_soc.V2, sys.executable
G = "--fw-flags=-DFAST_GAP"
B = [G, "--tb=board", "--sram=fpga"]
SOC = {  # name: (hops, options); the archived results are in evidence/g7/soc_runs and evidence/g8/sim
    "C02": (12, [G]), "C03": (12, [G, "--rtl-params=SEQ_QD:4"]), "C04": (12, [G, "--rtl-params=SEQ_QD:16"]),
    "C05": (12, [G, "--rtl-params=SEQ_W:10"]), "C06": (12, [G, "--rtl-params=SEQ_W:12"]), "C07": (12, [G, "--rtl-params=SEQ_CERT:1"]),
    "C08": (12, [G, "--rtl-params=SEQ_CERT:1,SEQ_CSCHEME:1"]), "C09": (12, [G, "--core=v1_zmmul"]), "C13": (12, [G, "--rtl-params=DMEM_DELAY:2"]),
    "g8b_f9": (4, B), "g8r_f9": (8, B + ["--rtl-params=CPU_REQ_REG:1"]), "g8d_f9": (8, B + ["--rtl-params=CPU_REQ_REG:1,CPU_REQ_DEC:1"])}
RUN = uuid4().hex[:6]
OUT = os.path.join(V2, "evidence", "runs", f"fw2_regress_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}_{RUN}")


def sh(name, args):
    r = subprocess.run([PY, "-B", *args], cwd=HERE, capture_output=True, text=True)
    text = (r.stdout + r.stderr).strip()
    if r.returncode:
        open(os.path.join(OUT, name + ".txt"), "w", encoding="utf-8", newline="\n").write(text + "\n")
    return r.returncode, text


def result(work):
    p = os.path.join(HERE, "work_" + work, "result.json")
    return json.load(open(p)) if os.path.exists(p) else {}


def wrap(case):
    rc, _ = sh("wrap_" + case, ["wrap32.py", case])
    r = result("wrap32_" + case)
    return "wrap_" + case, dict(ok=rc == 0, hops=r.get("hops_checked"), right=r.get("hops_ok"), goes_back_in_hop=r.get("goes_back_in_hop"),
                                ended=r.get("ended"), expected=r.get("expected"), seq_errors=r.get("seq_errors", [])[:1])


def whole(_):
    rc, _ = sh("whole", ["fw2_long.py"])
    return "whole", dict(ok=rc == 0, **{k: r["result"] for k, r in result("fw2_long").items()})


def soc(case):
    hops, opts = SOC[case]
    work = f"fwr_{RUN}_{case}"
    sh("soc_" + case, ["run_soc.py", work, g7.F9, "128", g7.F9S, str(hops), *opts])
    r = result(work)
    old = f"g8/sim/{case}.json" if case.startswith("g8") else f"g7/soc_runs/work_dse_{case}_f9.json"
    before = json.load(open(os.path.join(V2, "evidence", *old.split("/"))))
    return "soc_" + case, dict(ok=r.get("verdict") == "PASS" and r["hops_checked"] == hops, hops=r.get("hops_checked"), right=r.get("hops_ok"),
                               cycles_per_hop=r.get("steady_cycles_per_hop"), archived_cycles_per_hop=before["steady_cycles_per_hop"])


def h2t(_):
    work = f"fwr_{RUN}_h2t"
    code = (f"import sys; sys.path[:0] = [r'{os.path.join(V2, 'verify', 'h2t')}', r'{HERE}']; import run, run_soc; "
            "run_soc.rtl_files = lambda *a: list(map(str, run.sources('h2t'))); "
            f"sys.argv = ['run_soc.py', '{work}', r'{g7.F9}', '128', r'{g7.F9S}', '12', '{G}']; run_soc.main()")
    sh("h2t_f9", ["-c", code])
    r = result(work)
    return "h2t_f9", dict(ok=r.get("verdict") == "PASS" and r["hops_checked"] == 12, hops=r.get("hops_checked"), right=r.get("hops_ok"),
                          cycles_per_hop=r.get("steady_cycles_per_hop"))


def mut(m):
    name, target = m
    tag = f"{RUN}_{name}"
    extra, tool = ([], "") if target == "-" else ([f"--tool=mutants/{name}.py"], f"mutants/{name}.py") if target == "tool" else \
        ([f"--swap={target}:mutants/{name}.sv"], None)
    v = {k: x["verdict"] for k, x in g7.tests(tag, extra, tool=tool).items()}
    ok = set(v.values()) == {"PASS"} if target == "-" else "FAIL" in v.values() and "BUILD_ERROR" not in v.values()
    return "mut_" + name, dict(ok=ok, **v)


def fv2c(_):
    rc, text = sh("fv2c", ["test_fv2c.py"])
    return "fv2c", dict(ok=rc == 0, last=text.splitlines()[-1][:120])


def main():
    pick = sys.argv[1].split(",") if len(sys.argv) > 1 else None
    os.environ.setdefault("JOBS", "7")      # processes of fw2_long.py next to eight simulations
    jobs = [(whole, 0), (mut, ("control", "-"))] + [(mut, (n, t)) for n, t, _ in g7.MUT] + [(wrap, c) for c in sorted(wrap32.CASES, key=lambda c: c[:4] != "long")] + [(soc, c) for c in SOC] + \
        [(h2t, 0), (fv2c, 0)]
    jobs = [j for j in jobs if not pick or j[0].__name__ in pick or j[0] is mut and j[1][0] in pick]
    os.makedirs(OUT)
    git = lambda *a: subprocess.run(["git", *a], cwd=V2, capture_output=True, text=True, check=True).stdout  # noqa: E731
    files = {os.path.join(V2, "runtime", "fw2", f) for f in os.listdir(os.path.join(V2, "runtime", "fw2"))}
    files |= {os.path.join(HERE, "mutants", f) for f in os.listdir(os.path.join(HERE, "mutants")) if f.endswith((".sv", ".py"))}
    files |= {os.path.join(HERE, f) for f in ("fw2_regress.py", "fw2_long.py", "wrap32.py", "run_soc.py", "run_mutants_g7.py", "test_fv2c.py", "tb_soc.sv")}
    files |= {os.path.join(V2, "tools", "fv2c.py"), os.path.join(V2, "reference", "oracle.py"), os.path.normpath(os.path.join(HERE, g7.F9S))}
    files |= {os.path.normpath(p) for t in ("soc", "board") for p in run_soc.rtl_files(sram="fpga" if t == "board" else "macro", tb=t)}
    files |= {os.path.join(V2, *p.split("/")) for p, _, _ in wrap32.M.values()}
    lf = lambda p: open(p, "rb").read().replace(b"\r\n", b"\n")  # noqa: E731  (the digest of the bytes Git stores)
    meta = dict(name="fw2_regress", evidence_class="SIM (RTL of the whole SoC, behavioural SRAM models, xsim 2022.2)", utc=datetime.now(timezone.utc).isoformat(),
                commit=git("rev-parse", "HEAD").strip(), dirty=git("status", "--porcelain", "--untracked-files=no").splitlines(),
                command="cd v2/verify/soc; python fw2_regress.py " + " ".join(sys.argv[1:]),
                input_sha256_lf={os.path.relpath(p, os.path.dirname(V2)).replace("\\", "/"): hashlib.sha256(lf(p)).hexdigest() for p in sorted(files)})
    t0, res = time.time(), {}
    with ThreadPoolExecutor(9) as pool:
        for f in [pool.submit(fn, a) for fn, a in jobs]:
            name, r = f.result()
            res[name] = r
            print("ok " if r["ok"] else "BAD", name, {k: v for k, v in r.items() if k != "ok"}, flush=True)
    bad = [k for k, r in res.items() if not r["ok"]]
    meta.update(tests=len(res), not_as_expected=bad, seconds=round(time.time() - t0), results=res)
    json.dump(meta, open(os.path.join(OUT, "meta.json"), "w", encoding="utf-8", newline="\n"), indent=1)
    print("DONE", len(res), "tests, not as expected:", bad, os.path.basename(OUT), flush=True)
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
