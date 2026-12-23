"""The H2T regression (list of verify/h2t/regress_h2t5.ps1) on a P9 variant with its feature unused.
  python -B v2/p9/regress.py <item> [name ...]       from the repo root; writes p9/<item>/work_regress.json (not committed)
  python -B v2/p9/regress.py h2t arch arch_split isa    writes the reference p9/h2t_reference.json from unchanged H2T
Three scripts end with code 1 on H2T itself: arch (15 tests without a reference signature, 7 too large to build) and isa (5 directed cases
written for H2, which has no divide and no CSRs). For these the test is the one of ADR-0041 rule 2: every single result equals that of H2T.
Not in the list: div.py and pmp.py, which test modules that the variants take unchanged from H2T."""
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

P9 = Path(__file__).resolve().parent
RUNS = {"fw": ["suites.py", "fw", "verilator"], "fw_flat": ["suites.py", "fw", "verilator", "g1_flat"], "fw_gap": ["suites.py", "fw", "verilator", "g1_gap"],
        "arch": ["suites.py", "arch"], "arch_split": ["suites.py", "arch", "split"], "jobs": ["jobs.py"], "legacy": ["legacy.py"], "isa": ["suites.py", "isa"], "cert": ["run.py", "cert"],
        "soc": ["run.py", "soc"], "directed": ["run.py", "directed"], "core5": ["core5.py"], "core4": ["core4.py"], "core3": ["core3.py"],
        "core2": ["core2.py"], "core": ["core.py"]}
DETAIL = {"arch": ["results.json"], "arch_split": ["results.json"], "isa": ["work_directed/directed_result.json", "work_h2t/isa_diff_result.json"]}
REFERENCE = P9 / "h2t_reference.json"


def one(job):
    item, name = job
    t = time.time()
    p = subprocess.run([sys.executable, "-B", str(P9 / "on_variant.py"), item, *RUNS[name]], capture_output=True, text=True, errors="replace",
                       env=dict(os.environ, H2T_STAGE="p9" + item), cwd=P9.parents[1])
    lines = (p.stdout + p.stderr).splitlines()
    receipt = next((Path(v.strip()).name for v in lines if "evidence" in v and "runs" in v and f"p9{item}_" in v), None)
    ok, extra = p.returncode == 0, {}
    if name in DETAIL:
        files = [P9.parent / "evidence/runs" / str(receipt) / f for f in DETAIL[name]]
        extra["results"] = [json.loads(f.read_text()) if f.exists() else None for f in files]
        if item != "h2t":
            ok = None not in extra["results"] and extra["results"] == json.loads(REFERENCE.read_text())[name]["results"]
            extra["same_as_h2t"] = ok
    print(name, "PASS" if ok else "FAIL", f"{time.time()-t:.0f} s", receipt, "" if ok else lines[-4:], flush=True)
    return name, {"receipt": receipt, "seconds": round(time.time() - t), "tail": lines[-3:], "exit_code": p.returncode, "pass": ok, **extra}


item, names = sys.argv[1], sys.argv[2:] or list(RUNS)
with ThreadPoolExecutor(5) as pool:
    out = dict(pool.map(one, [(item, n) for n in names]))
if item == "h2t":
    REFERENCE.write_text(json.dumps({n: {k: v[k] for k in ("receipt", "exit_code", "results")} for n, v in out.items()}, indent=1) + "\n")
    raise SystemExit
path = P9 / item / "work_regress.json"
old = json.loads(path.read_text()) if path.exists() and sys.argv[2:] else {}
old.update(out)
path.write_text(json.dumps(old, indent=1))
print("ALL", all(v["pass"] for v in old.values()), len(old))
