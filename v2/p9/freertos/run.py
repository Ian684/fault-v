"""FreeRTOS V11.3.3 on the unmodified H2T RTL (ADR-0041), Verilator. python -B v2/p9/freertos/run.py [quick]"""
import shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common import finish, h2t_sources, receipt, verilator_copy, wsl, wslpath  # noqa: E402

W = "/home/anton/fv2_p9/freertos"
NAMES = {4: "regcheck1", 5: "regcheck2", 7: "queue_items", 9: "inherited", 10: "high_rounds", 12: "timer_calls", 13: "stream_words",
         15: "sequencer_irqs", 17: "context_switch_cycles", 18: "free_heap", 19: "stack_margin_words", 20: "worst_tick_error_cycles",
         22: "slowest_stream_wake_cycles", 2: "ticks"}
# case: (tick, end ticks, extra defines, edit of portContext.h, stream words, gap)
CASES = {"fast": (31250, 1200, "", "", 1000, 17000), "real": (62500, 1000, "", "", 1500, 30000),
         "bad_register": (20000, 1200, "", r"/load_x +x31,/d", 0, 1), "bad_tick": (20000, 300, "-DREAL_TICK=19000", "", 0, 1),
         "bad_stack": (20000, 300, "-DOVERFLOW", "", 0, 1)}
if "quick" in sys.argv:
    del CASES["real"]


def one(name):
    tick, end, _, _, words, gap = CASES[name]
    log = wsl(HERE / "sim.sh", W, name, words, gap, tick * (end + 200) + 200000, timeout=1000)
    log = log.stdout + log.stderr
    r = {int(l.split()[1]): int(l.split()[2], 16) for l in log.splitlines() if l.startswith("R ")}
    return name, log, r


def judge(name, r):
    tick, end, _, _, words, _ = CASES[name]
    done = r[0] == 0xD07E
    good = (done and r[1] == 0 and r[2] >= 1000 and r[4] > 0 and r[5] > 0 and r[6] == 0 and r[8] == 0 and r[9] > 0 and r[10] > 0
            and r[11] == 0 and abs(r[12] - r[2] // 5) <= 1 and r[13] == words and r[14] == 0 and r[15] > 0 and r[16] == 0
            and r[21] == 0 and r[20] < tick)
    out = {NAMES[i]: r[i] for i in sorted(NAMES)}
    if name in ("fast", "real"):
        return dict(out, **{"pass": good})
    caught = {"bad_register": r[6] != 0, "bad_tick": done and r[20] >= tick,
              "bad_stack": r[0] == 0xBAD and r[1] == 0xE0000158}[name]
    return dict(control=True, code=hex(r[1]), regfail=hex(r[6]), tick_error=r[20], would_pass=good, **{"pass": caught and not good})


def main():
    files = h2t_sources()
    own = [p for p in HERE.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    root = receipt("freertos", files + own + [HERE.parent / "common.py"], kernel="FreeRTOS-Kernel V11.3.3", simulator="Verilator")
    with tempfile.TemporaryDirectory() as t:
        verilator_copy(files, Path(t))
        lines = ""
        for n, (tick, end, d, edit, *_) in CASES.items():
            real = "" if "REAL_TICK" in d else f"-DREAL_TICK={tick}"
            lines += f"{n}|-DTICK_CYCLES={tick} -DEND_TICKS={end} {real} {d}|{edit}\n"
        b = wsl(HERE / "build.sh", wslpath(HERE), wslpath(t), W, stdin=lines)
    (root / "build.txt").write_text(b.stdout + b.stderr, encoding="utf8")
    if b.returncode:
        print(b.stdout[-3000:], b.stderr[-3000:]); sys.exit(1)
    res = {}
    with ThreadPoolExecutor(5) as ex:
        for name, log, r in ex.map(one, CASES):
            (root / f"{name}.log").write_text(log, encoding="utf8")
            res[name] = judge(name, r) if len(r) == 32 else {"pass": False, "log": log[-400:]}
            print(name, res[name], log.splitlines()[-34:-32] if len(r) == 32 else "")
    sums = subprocess.run(["wsl", "-d", "Ubuntu-D", "--", "cat", W + "/kernel.sha256"], capture_output=True, text=True).stdout
    (root / "kernel.sha256").write_text(sums)
    sys.exit(not finish(root, res))


if __name__ == "__main__":
    main()
