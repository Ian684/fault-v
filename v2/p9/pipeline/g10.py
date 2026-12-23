"""Cycles of the G10 configurations on H2T and on the pipelined core: python -B v2/p9/pipeline/g10.py <out folder> [config ...]
B6-B10 run with the G10 runner (benchmarks/g10/run_g10.py, unchanged): primary speech model, hop 256, 12 hops of the tuning stream, every
hop checked against the oracle. Writes <out>/<target>_<config>.json. The scalar firmware (B3) is part of regress.py (fw, fw_flat, fw_gap)."""
import json
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

P9 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P9))
import common  # noqa: E402

RUN = """import sys; sys.path[:0] = [r"{p9}", r"{g10}"]
import common, run_soc
files = common.h2t_sources({folder})
run_soc.rtl_files = lambda *a, **k: list(map(str, files))
import run_g10
sys.argv = ["run_g10.py", *{args}]
run_g10.main()"""


def one(job):
    target, cfg, out = job
    unit = f"p9_{out.name}_{target}"
    rec = out / f"{target}_{cfg}.json"
    args = [cfg, str(common.h2t_run.MODEL), "256", str(common.h2t_run.STREAM), "12", str(rec), "--unit=" + unit]
    folder = "None" if target == "h2t" else f'r"{P9 / target / "rtl"}"'
    p = subprocess.run([sys.executable, "-B", "-c", RUN.format(p9=P9, g10=common.V2 / "benchmarks/g10", folder=folder, args=args)],
                       capture_output=True, text=True, cwd=common.ROOT)
    if not rec.exists():
        return target, cfg, {"status": (p.stdout + p.stderr)[-600:]}
    r = json.loads(rec.read_text())
    work = Path(r["work"])
    if work.name.startswith("work_g10_") and unit in work.name:
        shutil.rmtree(work, ignore_errors=True)
    return target, cfg, r


def main(out, configs):
    out.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(one, [(t, c, out) for c in configs for t in ("h2t", "pipeline")]))
    table = {}
    med = lambda v: sorted(v)[len(v) // 2]
    for target, cfg, r in rows:
        ok = r["status"] == "OK" and r["exact"]
        table.setdefault(cfg, {})[target] = {"status": r["status"], "pass": ok} | ({"latency (l2, median of hops 3-11)": med(r["l2"][3:]), "engine busy": med(r["l0"][3:]), "cls": r["cls"], "jobs": sum(r["jobs"])} if ok else {})
    for cfg, t in table.items():
        t["pass"] = all(v["pass"] for v in t.values()) and all(t["h2t"][k] == t["pipeline"][k] for k in ("cls", "jobs"))
    return table


if __name__ == "__main__":
    res = main(Path(sys.argv[1]).resolve(), sys.argv[2:] or ["B6", "B7", "B8", "B9", "B10"])
    print(json.dumps(res, indent=1))
