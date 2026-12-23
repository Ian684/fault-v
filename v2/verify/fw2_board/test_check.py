"""Controls of check.py: receipts of a rehearsal are changed in one place, and check.py has to refuse every one of them.

  python test_check.py <session folder of a rehearsal> <its receipts folder>
"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from multiprocessing.pool import ThreadPool

import numpy as np

import check

JOBS = ("fast", "fast_old", "s48_plain_old", "f9_default")


def raw(d, name, change, rehash=True):
    """Changes the words that the board wrote, and the hash in the receipt with them."""
    p = os.path.join(d, f"{name}.raw.bin")
    a = np.fromfile(p, "<u4").reshape(-1, 2)
    a = change(a)
    a.tofile(p)
    if rehash:
        edit(d, name, lambda r: r["files"].update({f"{name}.raw.bin": check.sha(p)}))


def edit(d, name, change):
    p = os.path.join(d, "receipts.jsonl")
    rows = [json.loads(x) for x in open(p)]
    change(next(r for r in rows if r.get("name") == name or r["t"] == name))
    open(p, "w").write("".join(json.dumps(r) + "\n" for r in rows))


def flip(at):
    def f(a):
        a[at, 1] ^= 1
        return a
    return f


def block(d):
    p = os.path.join(d, "f9_default.blocks.bin")
    a = np.fromfile(p, "<u4")
    a[0] ^= 1
    a.tofile(p)
    edit(d, "f9_default", lambda r: r["files"].update({"f9_default.blocks.bin": check.sha(p)}))


def as_right(d):                                                  # a control that does not fail
    shutil.copy(os.path.join(d, "fast.raw.bin"), os.path.join(d, "fast_old.raw.bin"))
    shutil.copy(os.path.join(d, "fast.blocks.bin"), os.path.join(d, "fast_old.blocks.bin"))
    good = next(r for r in map(json.loads, open(os.path.join(d, "receipts.jsonl"))) if r.get("name") == "fast")
    edit(d, "fast_old", lambda r: r.update(good, name="fast_old", files={f.replace("fast.", "fast_old."): h for f, h in good["files"].items()}))


CHANGES = {
    "one bit of one logit": lambda d: raw(d, "fast", flip(37)),
    "one bit of one class": lambda d: raw(d, "fast", flip(10)),
    "one bit of a header": lambda d: raw(d, "fast", flip(11)),
    "a word changed after the board wrote it": lambda d: raw(d, "fast", flip(37), rehash=False),
    "one hop of a control wrong too early": lambda d: raw(d, "fast_old", flip(5)),
    "a wrong hop of a control differs from the RTL": lambda d: raw(d, "fast_old", flip(263)),
    "a control that does not fail": as_right,
    "a stop without the error word": lambda d: raw(d, "s48_plain_old", lambda a: a[:-1]),
    "the last hop missing": lambda d: raw(d, "f9_default", lambda a: a[:-11]),
    "CRC of a block": block,
    "CRC-32 of the PL": lambda d: edit(d, "f9_default", lambda r: r.update(hw_crc=r["hw_crc"] ^ 1)),
    "CRC-32 of the PL and of the host program": lambda d: edit(d, "f9_default", lambda r: r.update(hw_crc=r["hw_crc"] ^ 1, host_crc=r["host_crc"] ^ 1)),
    "one word pushed twice": lambda d: edit(d, "fast", lambda r: r.update(hw_pushed=r["hw_pushed"] + 1)),
    "one word not consumed": lambda d: edit(d, "fast", lambda r: r.update(hw_consumed=r["hw_consumed"] - 1)),
    "one result word too many": lambda d: edit(d, "fast", lambda r: r.update(hw_count=r["hw_count"] + 1)),
    "a FIFO overflow": lambda d: edit(d, "fast", lambda r: r.update(status=r["status"] | 0x40)),
    "the boot failed": lambda d: edit(d, "fast", lambda r: r.update(booted=False)),
    "another session": lambda d: edit(d, "begin", lambda r: r.update(session_sha256="0" * 64)),
    "another firmware image on the board": lambda d: edit(d, "begin", lambda r: r["sha256"].update({"fast.imem.bin": "0" * 64})),
    "another design in the PL": lambda d: edit(d, "begin", lambda r: r["regs"].update(PARAMS=0)),
    "another clock": lambda d: edit(d, "begin", lambda r: r.update(rehearsal=False, fclk0_mhz=50.0)),
    "a store that pushes twice": lambda d: edit(d, "mmio_check", lambda r: r.update(ok=False)),
    "an interrupted run": lambda d: edit(d, "end", lambda r: r.update(ok=False)),
}


def refused(args):
    what, ses, rec = args
    with tempfile.TemporaryDirectory() as tmp:
        d = os.path.join(tmp, "rec")
        shutil.copytree(rec, d)
        if what:
            CHANGES[what](d)
        sys.argv, os.environ["JOBS"] = ["check.py", ses, d, os.path.join(tmp, "s.json")], "1"
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            try:
                check.main()
            except SystemExit as e:
                return what, bool(e.code), out.getvalue()


def main():
    ses, rec = sys.argv[1:3]
    with tempfile.TemporaryDirectory() as tmp:                    # the same session with four of its jobs
        small, few = os.path.join(tmp, "ses"), os.path.join(tmp, "rec")
        shutil.copytree(ses, small, ignore=shutil.ignore_patterns("*.tar.gz"))
        shutil.copytree(rec, few)
        s = json.load(open(os.path.join(small, "session.json")))
        s["jobs"] = [j for j in s["jobs"] if j["name"] in JOBS]
        json.dump(s, open(os.path.join(small, "session.json"), "w"))
        rows = [json.loads(x) for x in open(os.path.join(few, "receipts.jsonl"))]
        rows = [r for r in rows if r["t"] != "job" or r["name"] in JOBS]
        rows[0]["session_sha256"] = check.sha(os.path.join(small, "session.json"))
        open(os.path.join(few, "receipts.jsonl"), "w").write("".join(json.dumps(r) + "\n" for r in rows))
        with ThreadPool(6) as pool:
            res = list(pool.map(run, [(w, small, few) for w in [None, *CHANGES]]))
    bad = [w for w, no, _ in res if no != bool(w)]
    for w, no, out in res:
        print("refused " if no else "accepted", w or "(nothing changed)", "|", out.strip().splitlines()[-1][-90:] if out else "")
    print("OK" if not bad else f"NOT AS EXPECTED: {bad}", len(CHANGES), "changes")
    sys.exit(bool(bad))


def run(args):                                                    # each in its own process: check.py reads sys.argv and uses a pool
    r = subprocess.run([sys.executable, "-B", __file__, "--one", *(a or "" for a in args)], capture_output=True, text=True, cwd=os.path.dirname(os.path.abspath(__file__)))
    return args[0], r.returncode != 0, r.stdout + r.stderr


if __name__ == "__main__":
    if sys.argv[1] == "--one":
        what, no, out = refused((sys.argv[2] or None, *sys.argv[3:5]))
        print(out)
        sys.exit(no)
    main()
