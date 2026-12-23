"""Runs programs on a simulator of build.sh and checks each trace with model.py. Runs in WSL:

  python3 -I lockstep.py <simulator folder> <variant> <first seed> <count> [jobs]      random programs; prints one JSON line
  python3 -I lockstep.py same <folder A> <folder B> <first seed> <count> <columns>     the programs of "h2t" must give the same trace, cycle
                                                                                       by cycle, on both (first <columns> of the state lines)
"""
import json
import random
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import model  # noqa: E402
import progs  # noqa: E402
from asm import image  # noqa: E402

VARIANTS = {"h2t": (progs.Program, {}, 0x888)}       # program class, options of the model, lines that the bench toggles
for item in ("clic", "smode", "pipeline"):
    if (HERE.parent / item / "programs.py").exists():
        sys.path.insert(0, str(HERE.parent / item))
        sys.modules.pop("programs", None)
        VARIANTS.update(__import__("programs").VARIANTS)
        sys.path.pop(0)


class Unused(progs.Program):
    """Does not touch the CSRs that exist only in a variant: 0x7c1 switches a feature on, 0x7a0 is tselect of the debug variant."""
    csrs = [n for n in progs.CSRS if n not in (0x7c1, 0x7a0)]


def run(sim, folder, code, data, seed, cycles, stall, rate, mask, **options):
    """Returns (events, hart); raises model.Mismatch."""
    folder = Path(folder)
    image(folder / "image", code, data)
    p = subprocess.run([sim + "/obj_dir/cosim", folder / "image", folder / "trace", *map(str, (seed, cycles, stall, rate)), f"{mask:x}"], capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(p.stdout + p.stderr)
    hart = model.Hart(code, data, **options)
    with open(folder / "trace") as f:
        return model.check(hart, f), hart


def one(job):
    sim, variant, seed = job
    make, options, mask = VARIANTS[variant]
    r = random.Random(seed)
    code, data = make(r).build(r.choice([0x800, 0x1000, 0x2000]))
    stall, rate = r.choice([0, 0, 10, 40]), r.choice([0, 100, 400, 1500])
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        try:
            n, hart = run(sim, d, code, data, seed, 400000, stall, rate, mask, **options)
            return seed, n, dict(hart.seen), None
        except model.Mismatch as e:
            return seed, 0, {}, str(e)


def trace(sim, d, seed):
    mask = 0x888
    r = random.Random(seed)
    code, data = Unused(r).build(0x1000)
    image(Path(d) / "image", code, data)
    subprocess.run([sim + "/obj_dir/cosim", d + "/image", d + "/trace", str(seed), "400000", r.choice(["0", "20"]), r.choice(["0", "400"]), f"{mask:x}"], check=True)
    return open(d + "/trace").read().splitlines()


def same(job):
    a, b, seed, columns = job
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d, tempfile.TemporaryDirectory(dir="/dev/shm") as e:
        x, y = trace(a, d, seed), trace(b, e, seed)
    def cut(t):
        return [" ".join(v.split()[:columns + 1]) if v[0] == "C" else v for v in t]
    return seed, len(x), cut(x) == cut(y)


def compare(a, b, first, count, columns):
    with ProcessPoolExecutor(12) as pool:
        out = list(pool.map(same, [(a, b, s, columns) for s in range(first, first + count)], chunksize=4))
    bad = [s for s, _, ok in out if not ok]
    print(json.dumps({"programs": count, "trace lines": sum(n for _, n, _ in out), "different": bad[:10], "pass": not bad}))


def main():
    if sys.argv[1] == "same":
        return compare(sys.argv[2], sys.argv[3], *map(int, sys.argv[4:7]))
    sim, variant, first, count = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    jobs = int(sys.argv[5]) if len(sys.argv) > 5 else 12
    events, seen, bad = 0, Counter(), []
    with ProcessPoolExecutor(jobs) as pool:
        for seed, n, s, error in pool.map(one, [(sim, variant, s) for s in range(first, first + count)], chunksize=4):
            events += n
            seen.update(s)
            if error:
                bad.append((seed, error))
    print(json.dumps({"variant": variant, "programs": count, "events": events, "failed": len(bad), "first failures": bad[:5], "seen": dict(sorted(seen.items())), "pass": not bad}))


if __name__ == "__main__":
    main()
