"""Shows that audit.py accepts a correct set of traces and refuses every changed one. Opens no test data.

  python -I test_audit.py <ecosystem repository> <commit>

The set is made of the pilot's traces of the tune fold: 30 invented patients with the same words and stretched clocks, and
invented B10 records. The statistics are compared with the frozen ones of G10 (benchmarks/g10/analyze.py).
"""
import copy
import importlib.util
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import audit as a  # noqa: E402

import numpy as np  # noqa: E402


def stretch(log, percent):
    """The same run on a clock that needs percent % of the cycles."""
    rows, last = [], 0
    for line in log.splitlines():
        f = line.split()
        if f[0] == "PORT":
            last = max(last + 1, int(f[1]) * percent // 100)
            line = f"PORT {last} {last * 10 + 645} {f[3]}"
        elif f[0] == "HALT":
            line = " ".join([*f[:3], f"cycles={last + 99}", *f[4:]])
        rows.append(line)
    return "\n".join(rows) + "\n"


def main(folder, commit):
    repo = a.Repository(folder, commit)
    reg, _ = a.registration(repo)
    _, files = a.archive(repo, "evidence/" + reg["pilot"])
    traces, units, rng = a.unpack(files["traces.tar.gz"]), [f"p{i}" for i in range(30)], random.Random(1)
    jobs = [((m, h, k), (m, h, n, x)) for m, h, n in a.CELLS for k, x in (
        ("tune", np.load(a.DATA / "tune" / f"{m}.npy", allow_pickle=False)[:n * h]),
        ("noise", np.random.default_rng(20261222).integers(-128, 128, n * h, dtype=np.int8)))]
    refs = a.references(jobs)
    want = {(m, h, u): refs[m, h, "tune"] for m, h, _ in a.CELLS for u in units}
    logs = {(c, m, h, u): stretch(traces[f"{c}_{m}_{h}_tune"], rng.randint(90, 130)) for c in a.CORES for m, h, _ in a.CELLS for u in units}
    level = {("ecg5_flat", 32): 5500, ("ecg5_flat", 64): 6400, ("ecg5_gap", 32): 24000, ("ecg5_gap", 64): 60000}   # one cell each way
    b10 = {(m, h, u): dict(status="OK", exact=True, errors=[], l2=[rng.randint(level[m, h] * 9 // 10, level[m, h] * 11 // 10) for _ in range(5000 // h)],
                           cls=[c for c, _ in refs[m, h, "tune"]] + [0] * (5000 // h - n)) for m, h, n in a.CELLS for u in units}
    good = a.judge(units, logs, want, b10)
    assert good["complete"] and good["exact_hops"] == 3 * 30 * sum(n for *_, n in a.CELLS)
    theirs = json.loads(json.dumps(good))
    a.same(good["comparisons"], theirs)
    seen = {r["verdict"] for r in good["comparisons"]}
    assert seen == {"CANDIDATE_FASTER", "BASELINE_FASTER", "NO_CLAIM"}, seen

    # the frozen statistics of G10 give the same numbers
    spec = importlib.util.spec_from_file_location("g10_analyze", HERE.parent / "g10/analyze.py")
    g10 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g10)
    for r in good["comparisons"]:
        m, h, n = r["model"], r["hop"], r["hops"]
        runs = {}
        for u in units:
            runs[r["base"], m, h, u] = dict(status="OK", exact=True, l2=a.cycles(r["base"], logs[r["base"], m, h, u], want[m, h, u]))
            runs["B10", m, h, u] = dict(b10[m, h, u], l2=b10[m, h, u]["l2"][:n])
        p = g10.paired(runs, r["base"], "B10", m, h, units)
        assert p["n_ok"] == 30 and np.allclose([p["median"], *p["ci95"]], [r["median"], *r["ci95"]], rtol=1e-12, atol=0), (r["base"], m, h)
    print("accepted:", len(logs), "traces,", good["exact_hops"], "hops; the statistics of G10 agree in", len(good["comparisons"]), "comparisons")

    count = 0

    def refuse(name, call):
        nonlocal count
        try:
            call()
        except a.Wrong:
            count += 1
            return
        raise SystemExit(f"NOT NOTICED: {name}")

    # one trace
    cell = ("ecg5_gap", 64)
    ref = refs[(*cell, "tune")]
    for core in a.CORES:
        log = traces[f"{core}_{cell[0]}_{cell[1]}_tune"]
        lines = log.splitlines()
        a.cycles(core, log, ref)

        def edit(index, old, new):
            changed = list(lines)
            assert old in changed[index], (changed[index], old)
            changed[index] = changed[index].replace(old, new, 1)
            return "\n".join(changed)

        first = [line.split() for line in lines[:9]]
        other = lambda word: f"{int(word, 16) ^ 1:08x}"  # noqa: E731
        changes = {f"word {i}": edit(i, first[i][3], other(first[i][3])) for i in (0, 1, 2, 6, 7, 8)}
        changes |= {
            "time of one write": edit(5, first[5][2], str(int(first[5][2]) + 10)),
            "clock of one write": edit(5, " " + first[5][1] + " ", f" {int(first[5][1]) + 1} "),
            "two clocks exchanged": edit(4, f"{first[4][1]} {first[4][2]}", f"{first[5][1]} {first[5][2]}"),
            "a hop left out": "\n".join(lines[9:]), "a write left out": "\n".join(lines[:3] + lines[4:]),
            "a write twice": "\n".join(lines[:4] + lines[3:]), "no last word": "\n".join(lines[:-4] + lines[-3:]),
            "a bad status": edit(-3, "status=1", "status=0"), "another end": edit(-3, a.END[core], a.END[core][:-1] + "0"),
            "no DONE": "\n".join(lines[:-2] + lines[-1:]), "a timeout": "\n".join(lines[:-2] + ["TIMEOUT"] + lines[-2:]),
            "the stack in the data": "\n".join(lines[:-1] + ["STACK 10002210 10002200"]), "no stack line": "\n".join(lines[:-1]),
            "an empty log": "", "a log cut in the middle": "\n".join(lines[:len(lines) // 2]),
        }
        if core != "B3":
            changes["a bad access"] = edit(-3, "bad_access=0", "bad_access=1")
        for name, text in changes.items():
            refuse(f"{core}: {name}", lambda text=text: a.cycles(core, text, ref))
        refuse(f"{core}: the trace of another input", lambda: a.cycles(core, traces[f"{core}_{cell[0]}_{cell[1]}_noise"], ref))

    # a failed patient stays in the denominator
    for name, change in (("missing", None), ("wrong", "x")):
        broken = dict(logs)
        key = "B5", "ecg5_flat", 32, "p7"
        broken.pop(key) if change is None else broken.update({key: change})
        r = [r for r in a.judge(units, broken, want, b10)["comparisons"] if r["primary"]][0]
        assert (r["verdict"], r["n_units"], r["n_ok"], r["failed_or_missing"]) == ("INCOMPLETE", 30, 29, ["p7"]) and "p7" in r["reasons"], name
        count += 1

    # a B10 record that is not the frozen exact one
    for name, change in (("class", lambda r: r["cls"].__setitem__(3, r["cls"][3] ^ 1)), ("status", lambda r: r.update(status="TIMEOUT")),
                         ("not exact", lambda r: r.update(exact=False)), ("short", lambda r: r["l2"].pop())):
        changed = copy.deepcopy(b10)
        change(changed["ecg5_gap", 32, "p3"])
        refuse(f"B10 {name}", lambda changed=changed: a.judge(units, logs, want, changed))

    # the other side's table
    def table(change):
        t = copy.deepcopy(theirs)
        change(t["comparisons"])
        a.same(good["comparisons"], t)
    for name, change in {
        "median": lambda t: t[2].update(median=t[2]["median"] * (1 + 1e-9)), "low end": lambda t: t[2]["ci95"].__setitem__(0, 1.0),
        "high end": lambda t: t[2]["ci95"].__setitem__(1, 9.0), "verdict": lambda t: t[2].update(verdict="LIMITED"),
        "number of patients": lambda t: t[2].update(n_ok=29), "failed list": lambda t: t[2].update(failed_or_missing=["p1"]),
        "hops": lambda t: t[2].update(hops=70), "primary": lambda t: t[3].update(primary=not t[3]["primary"]),
        "one patient": lambda t: t[2]["cycles"]["p4"].__setitem__(0, t[2]["cycles"]["p4"][0] + .5),
        "patient missing": lambda t: t[2]["cycles"].pop("p4"), "comparison missing": lambda t: t.pop(), "order": lambda t: t.reverse(),
    }.items():
        refuse("table: " + name, lambda change=change: table(change))

    # the limits of the claim
    limits = [(1.05, (1.01, 1.1), "CANDIDATE_FASTER"), (1.0499, (1.01, 1.1), "NO_CLAIM"), (1.2, (1.0, 1.3), "NO_CLAIM"),
              (1 / 1.05, (.9, .99), "BASELINE_FASTER"), (.953, (.9, .99), "NO_CLAIM"), (.8, (.7, 1.0), "NO_CLAIM"), (1.0, (.99, 1.01), "NO_CLAIM")]
    for median, interval, answer in limits:
        assert a.verdict(30, 30, median, interval) == answer, (median, interval)
    assert a.verdict(29, 29, 2, (1.9, 2.1)) == "LIMITED" and a.verdict(30, 29, 2, (1.9, 2.1)) == "INCOMPLETE"
    print("OK", count, "changes noticed,", len(limits) + 2, "limits of the claim")


if __name__ == "__main__":
    main(*sys.argv[1:])
