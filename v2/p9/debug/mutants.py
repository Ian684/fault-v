"""Negative control: broken copies of the debug variant must fail halts or directed.   (WSL)
  python3 -I mutants.py <source folder of verilator_copy> <work> <operations> [name ...]"""
import json
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
src, work, n = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3]


def run(cmd, cwd, seconds):
    try:
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=seconds)
    except subprocess.TimeoutExpired:
        return None


def one(line):
    name, file, old, new = (v.strip() for v in line.split(";;"))
    copy, out = work / f"src_{name}", work / name
    shutil.rmtree(copy, ignore_errors=True)
    shutil.copytree(src, copy)
    f = next(copy.glob(f"*_{file}"))
    text = f.read_bytes().decode("utf8", "surrogateescape")
    assert text.count(old) == 1, (name, text.count(old))
    f.write_bytes(text.replace(old, new).encode("utf8", "surrogateescape"))
    b = subprocess.run(["env", "JOBS=4", "bash", HERE / "bench/build.sh", copy, out, "halts", "directed"], capture_output=True, text=True)
    if b.returncode:
        return name, {"error": b.stdout[-400:] + b.stderr[-200:], "pass": False}
    found = []
    d = run(["./directed", work / "directed.txt"], out, 40)
    found += ["directed: no end"] if d is None else [f"directed {v['test']}: {v['error'][:110]}" for v in map(json.loads, d.stdout.splitlines()) if not v["pass"]]
    for seed in ("1", "2", "3"):
        h = run(["./halts", work / f"halts{seed}.txt", seed, n], out, 40)
        error = "no end" if h is None else json.loads(h.stdout)["error"] if h.stdout else "crash"
        if error:
            found.append(f"halts {seed}: {error}")
            break
    shutil.rmtree(out)
    return name, {"change": f"{old} -> {new}", "found by": found, "pass": bool(found)}


lines = [v for v in (HERE / "mutants.txt").read_text(encoding="utf8").splitlines() if v.strip() and v[0] != "#"]
if sys.argv[4:]:
    lines = [v for v in lines if v.split(";;")[0].strip() in sys.argv[4:]]
work.mkdir(parents=True, exist_ok=True)
subprocess.run([sys.executable, "-I", HERE / "bench/directed_program.py", work / "directed.txt"], check=True)
for s in "123":
    subprocess.run([sys.executable, "-I", HERE / "bench/halt_program.py", s, work / f"halts{s}.txt"], check=True)
with ThreadPoolExecutor(5) as pool:
    res = dict(pool.map(one, lines))
res = {"mutants": res, "pass": all(v["pass"] for v in res.values())}
(work / "mutants.json").write_text(json.dumps(res, indent=1))
for k, v in res["mutants"].items():
    print("ok " if v["pass"] else "NOT FOUND", k, "|", (v.get("found by") or [v.get("error", "")])[0][:170])
print("PASS" if res["pass"] else "FAIL")
