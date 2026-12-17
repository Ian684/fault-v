"""E51: clean-checkout regression of the primary G10 metrics and the evidence receipts.

  python clean_checkout_check.py <frozen runs dir> [--cells=B10,B7]

1. `git clone --no-hardlinks -c core.autocrlf=false` (byte-exact checkout) of this repository at HEAD into a sibling folder (clean_<utc>, next to fault-v, so the
   data cache ../data stays where the frozen runner expects it). Nothing in the working tree is used.
2. In the clone: analyze.py report on the frozen records -> must equal evidence/g10/summary.json byte for byte;
   time_tables.py and l4_cold.py -> must equal evidence/g10/time_tables.json and l4_cold.json.
3. In the clone: re-run the primary cell (kws10_primary_flat, hop 256, speech_test_00) for each config in --cells with
   run_g10.py on the cached test stream; l2/l3/l0/cls/macs must equal the frozen record exactly.
4. Every "<sha256> *<path>" line in evidence/INDEX.md and evidence/{g8,g10}/SHA256SUMS is checked in the clone.
Writes evidence/runs/e51_clean_<utc>_<commit>/ (meta.json, result.json, logs). Evidence class: SIM.
"""
import hashlib, json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(HERE)
REPO = os.path.dirname(V2)
PY = sys.executable
runs = os.path.abspath(sys.argv[1])
opt = {a.split("=")[0][2:]: a.split("=", 1)[1] for a in sys.argv[2:] if "=" in a}
cells = opt.get("cells", "B10,B7").split(",")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def eol_variants(p):
    """sha256 of the file as checked out, with LF line ends and with CRLF line ends. The repository has
    core.autocrlf=true: CRLF files written on Windows are stored as LF blobs, while the receipts were hashed
    on the working-tree bytes. A match through a line-end variant is reported as such (eol=True)."""
    b = open(p, "rb").read()
    lf = b.replace(b"\r\n", b"\n")
    return {"exact": hashlib.sha256(b).hexdigest(), "lf": hashlib.sha256(lf).hexdigest(),
            "crlf": hashlib.sha256(lf.replace(b"\n", b"\r\n")).hexdigest()}


def same(a, b):
    va, vb = eol_variants(a), eol_variants(b)
    return va["exact"] == vb["exact"], va["lf"] == vb["lf"]


def git(*a, cwd=REPO):
    return subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


head = git("rev-parse", "HEAD")
utc = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
out = os.path.join(V2, "evidence", "runs", f"e51_clean_{utc}_{head[:7]}")
os.makedirs(out)
clone = os.path.join(os.path.dirname(REPO), f"clean_{utc}")
json.dump({"what": "E51 clean-checkout regression", "commit": head, "dirty": git("status", "--porcelain").splitlines(),
           "command": " ".join(sys.argv), "clone": clone, "frozen_runs": runs, "evidence_class": "SIM",
           "started_utc": utc}, open(os.path.join(out, "meta.json"), "w"), indent=1)
subprocess.run(["git", "clone", "-q", "--no-hardlinks", "-c", "core.autocrlf=false", REPO, clone], check=True)  # byte-exact blobs
git("checkout", "-q", head, cwd=clone)
assert git("status", "--porcelain", cwd=clone) == ""
cv2 = os.path.join(clone, "v2")
res = {"commit": head, "clone": clone, "checks": []}


def check(name, ok, **kw):
    res["checks"].append({"check": name, "ok": bool(ok), **kw})
    print(("PASS " if ok else "FAIL ") + name, kw if not ok else "", flush=True)


g10 = os.path.join(cv2, "benchmarks", "g10")
ev = os.path.join(cv2, "evidence", "g10")
tmp = os.path.join(out, "regen")
os.makedirs(tmp)
steps = [("analyze.py report", [PY, "analyze.py", "report", "registry.json", runs, os.path.join(tmp, "summary.json")], "summary.json"),
         ("time_tables.py", [PY, "time_tables.py", os.path.join(ev, "summary.json"), os.path.join(tmp, "time_tables.json")], "time_tables.json"),
         ("l4_cold.py", [PY, "l4_cold.py", runs, os.path.join(tmp, "l4_cold.json"), "--outs=" + os.path.join(ev, "l4_outs.json")], "l4_cold.json")]
for name, cmd, f in steps:
    r = subprocess.run(cmd, cwd=g10, capture_output=True, text=True)
    open(os.path.join(out, f + ".log"), "w").write(r.stdout + r.stderr)
    ex, lf = same(os.path.join(tmp, f), os.path.join(ev, f)) if os.path.exists(os.path.join(tmp, f)) else (False, False)
    check(name + " == evidence/g10/" + f, r.returncode == 0 and lf, exact_bytes=ex, eol=lf and not ex, rc=r.returncode)

reg = json.load(open(os.path.join(g10, "registry.json")))
cache = os.path.join(os.path.dirname(REPO), "data", "derived", "test_streams")
for cfg in cells:
    rec_f = os.path.join(runs, f"{cfg}_kws10_primary_flat_256_speech_test_00.json")
    old = json.load(open(rec_f))
    stream = [f for f in os.listdir(cache) if f.startswith("speech_test_00_")]
    assert len(stream) == 1, stream
    new_f = os.path.join(out, f"rerun_{cfg}.json")
    mpath = os.path.join(cv2, reg["models"]["kws10_primary_flat"])
    a = [PY, os.path.join(g10, "run_g10.py"), cfg, mpath, "256", os.path.join(cache, stream[0]), str(old["hops_checked"]),
         new_f, "--unit=speech_test_00"]
    t0 = time.time()
    r = subprocess.run(a, cwd=g10, capture_output=True, text=True)
    open(os.path.join(out, f"rerun_{cfg}.log"), "w").write(r.stdout + r.stderr)
    new = json.load(open(new_f)) if os.path.exists(new_f) else {}
    same = {k: new.get(k) == old.get(k) for k in ("status", "exact", "l2", "l3", "l0", "cls", "macs", "jobs")}
    check(f"rerun {cfg} primary speech_test_00 == frozen record", r.returncode == 0 and all(same.values()),
          fields=same, wall_s=round(time.time() - t0))

lines = []
for f in ("INDEX.md", "g8/SHA256SUMS", "g10/SHA256SUMS"):
    base = os.path.join(cv2, "evidence", os.path.dirname(f)) if "/" in f else cv2
    for m in re.finditer(r"^([0-9a-f]{64}) \*(\S+)$", open(os.path.join(cv2, "evidence", f), encoding="utf-8").read(), re.M):
        lines.append((f, m[1], os.path.normpath(os.path.join(base, m[2]))))
bad, eol, ignored = [], [], []
for f, h, p in lines:
    if not os.path.exists(p):
        # receipts may name files git ignores by design (e.g. *.backup.log): they cannot be in a clone; check them
        # in the original working tree and list them apart, never as reproduced from git
        rel = os.path.relpath(p, clone)
        if subprocess.run(["git", "check-ignore", "-q", rel], cwd=REPO).returncode == 0:
            w = os.path.join(REPO, rel)
            (ignored if os.path.exists(w) and h in eol_variants(w).values() else bad).append((f, rel))
            continue
    v = eol_variants(p) if os.path.exists(p) else {}
    if v.get("exact") == h:
        continue
    (eol if h in v.values() else bad).append((f, p))
check(f"receipts: {len(lines)} hashed files in INDEX.md + g8/g10 SHA256SUMS", not bad, bad=bad[:20],
      eol_only=len(eol), eol_files=[p for _, p in eol], gitignored_checked_in_worktree=[p for _, p in ignored])
res["finished_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
res["all_ok"] = all(c["ok"] for c in res["checks"])
json.dump(res, open(os.path.join(out, "result.json"), "w"), indent=1)
print("E51", "PASS" if res["all_ok"] else "FAIL", out)
sys.exit(0 if res["all_ok"] else 1)
