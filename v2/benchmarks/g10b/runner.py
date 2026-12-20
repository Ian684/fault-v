"""Adapt G10's work directory and Python invocations without editing frozen sources."""
import re
import subprocess
import time
import numpy as np
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from g10 import gate, run_g10
from g10b.common import HERE, model, read, save, sha


class Isolated:
    @staticmethod
    def run(args, **kw):
        if args[0] == sys.executable:
            args = [args[0], "-I", *args[1:]]
            if Path(args[2]).name == "run_soc.py":
                args[2:3] = [__file__, "prepare", str(Path(args[2]).parent)]
                Isolated.work = Path(args[4]) / ("work_" + args[5])
        result = subprocess.run(args, **kw)
        # Capture build.sh's nm output here, before run_soc consumes it.
        if args[0] == "wsl" and result.returncode == 0:
            end = re.search(r"(?mi)^([0-9a-f]+)\s+\w\s+__bss_end\s*$", result.stdout)
            if end:
                Isolated.work.joinpath("bss_end").write_text(end[1])
        return result


gate.subprocess = Isolated
run_g10.subprocess = Isolated


def prepare():
    soc = run_g10.run_soc
    soc.HERE = sys.argv[2]
    Isolated.work = Path(soc.HERE) / ("work_" + sys.argv[3])
    soc.subprocess = Isolated
    sys.argv[1:3] = []
    soc.main()


def instrument(work, files):
    word = (int((work / "bss_end").read_text(), 16) - 0x10000000) // 4
    if not 3584 <= word <= 4096 - 768 // 4:
        raise ValueError("bad stack boundary")
    tb = Path(files[-1]).read_text(encoding="utf8")
    monitor = (HERE / "lab11.svh").read_text().replace("@STACK_WORD@", str(word))
    anchor = "for (int k = 0; k < ni; k++)"
    if tb.count(anchor) != 1:
        raise ValueError("unexpected boot sequence")
    tb = tb.replace(anchor, "for (int j = STACK_WORD; j < 4096; j++) dmem[j] = PAINT;\n        " + anchor)
    path = work / "tb_lab.sv"
    path.write_text(tb.replace("    initial begin", monitor + "\n    initial begin"), encoding="utf8")
    return files[:-1] + [str(path)]


def parse(log, jobs):
    hops, pending, prev = [], [], [0] * 5
    for line in log.splitlines():
        if line.startswith("LAB_JOB "):
            entry, cycles = map(int, line.split()[1:])
            pending.append([entry, cycles])
        if line.startswith("LAB_HOP "):
            *counts, peak = map(int, line.split()[1:])
            delta = [x-y for x, y in zip(counts, prev, strict=True)]
            traffic = {name: dict(read=delta[i], written=write)
                       for name, i, write in (("imem", 0, 0), ("dmem", 1, delta[2]), ("scratch", 3, delta[4]))}
            hops.append(dict(l1=pending, bytes=traffic, stack_peak_bytes=peak))
            pending, prev = [], counts
    if pending or not hops or [len(h["l1"]) for h in hops] != jobs:
        raise ValueError("incomplete LAB11 trace")
    return hops


def worker():
    # Private process per cell. No change to the G10 record writer.
    root = Path(sys.argv.pop(1))
    run_g10.SOC = str(root)
    if "--overhead" in sys.argv:
        original = run_g10.run_soc.rtl_files
        run_g10.run_soc.rtl_files = lambda: instrument(Isolated.work, original())
    run_g10.main()


def run(out, reg, key, stream, overhead=False, label=None):
    cfg, m, hop, unit = key
    path = out / ("_".join(map(str, key)) + ".json")
    if path.exists():
        return read(path)
    out.mkdir(parents=True, exist_ok=True)
    dest = path.with_suffix(".partial")
    scratch = out / path.stem
    tune = unit == "gate"
    mp = model(reg["models"][m])
    n = 200 if tune else len(np.load(stream, allow_pickle=False)) // hop
    t = time.monotonic()
    ok, msg = gate.compiles(cfg, str(mp), hop) if tune else (True, "")
    if not ok:
        rec = dict(status="REJECTED_CAPACITY" if "capacity" in msg or "fit" in msg else "REJECTED", reason=msg)
    else:
        args = [sys.executable, "-I", __file__, scratch, cfg, mp, str(hop), stream, str(n), dest, f"--unit={unit}"]
        if tune:
            args.append("--epoch-at=100")
        if overhead:
            args.append("--overhead")
        result = subprocess.run(args, capture_output=True, encoding="utf8", errors="replace")
        if result.returncode or not dest.exists():
            log = (result.stdout + result.stderr)[-4000:]
            rec = dict(status="REJECTED_CAPACITY" if "region overflow" in log else "RUNNER_FAILED", log=log)
        else:
            rec = read(dest)
            if overhead and rec["status"] == "OK":
                log = (Path(rec["work"]) / "soc.log").read_text(errors="replace")
                try:
                    rec["lab11"] = parse(log, rec["jobs"])
                except ValueError as e:
                    rec["lab11_error"] = str(e)
    rec.update(config=cfg, model=m, hop=hop, unit=unit, wall_s=round(time.monotonic()-t), stream_sha256=sha(stream))
    if label:
        rec["label"] = label
    save(path, rec)
    print(path.stem, rec["status"], rec.get("lab11_error", ""), flush=True)
    return rec


if __name__ == "__main__":
    prepare() if sys.argv[1] == "prepare" else worker()
