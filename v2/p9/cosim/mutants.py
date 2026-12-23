"""Negative control: broken copies of a P9 core must fail the lock-step check.
  python3 -I mutants.py <item> <source folder of verilator_copy> <work> <programs> [name ...]    (WSL)
The list is p9/<item>/mutants.txt: name ;; file ;; old text ;; new text   (text without surrounding blanks; the old text occurs once)
A line that starts with "+" is a configuration: the tests must pass, with the entry "item:name" of VARIANTS."""
import json
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
item, src, work, programs = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]


def one(line):
    name, file, old, new = (v.strip() for v in line.split(";;", 3))
    good, name = name[0] == "+", name.lstrip("+")
    copy, out = work / f"src_{name}", work / name
    shutil.rmtree(copy, ignore_errors=True)
    shutil.copytree(src, copy)
    f = next(copy.glob(f"*_{file}"))
    text = f.read_text()
    assert text.count(old) == 1, (name, text.count(old))
    f.write_text(text.replace(old, new))
    b = subprocess.run(["bash", HERE / "build.sh", copy, out, f"+define+P9_{item.upper()}"], capture_output=True, text=True)
    if b.returncode:
        return name, {"error": b.stdout[-400:], "pass": False}
    p = subprocess.run([sys.executable, "-I", HERE / "lockstep.py", out, item + (":" + name if good else ""), "5001", programs, "3"], capture_output=True, text=True)
    r = json.loads(p.stdout) if p.stdout else {"failed": -1, "first failures": p.stderr[-300:]}
    shutil.rmtree(out)
    first = r["first failures"][0][1][:150] if r["failed"] > 0 else str(r["first failures"])[:300]
    return name, {"change": f"{old} -> {new}", "failed programs": r["failed"], "programs": int(programs), "first": first, "expected": "pass" if good else "fail",
                  "pass": r["failed"] == 0 if good else r["failed"] > 0}


lines = [v for v in (HERE.parent / item / "mutants.txt").read_text(encoding="utf8").splitlines() if v.strip() and v[0] != "#"]
if sys.argv[5:]:
    lines = [v for v in lines if re.split(r"\W", v.lstrip("+"))[0] in sys.argv[5:]]
work.mkdir(parents=True, exist_ok=True)
with ThreadPoolExecutor(4) as pool:
    res = dict(pool.map(one, lines))
res = {"mutants": res, "pass": all(v["pass"] for v in res.values())}
(work / "mutants.json").write_text(json.dumps(res, indent=1))
for k, v in res["mutants"].items():
    print(k, "ok" if v["pass"] else "NOT OK", v.get("failed programs"), v.get("first", v.get("error")))
print("PASS" if res["pass"] else "FAIL")
