"""Launch from worktree root with ../venv/Scripts/python.exe."""
import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import uuid

here = Path(__file__).resolve().parent
root = here.parents[4]
case, = sys.argv[1:]
rc_cases = ("rc_cec", "rc_cec_bad")
assert case in rc_cases + ("rtl", "route", "rtl_bad", "route_bad", "state", "state_bad", "equiv_rtl", "equiv_rtl_bad", "equiv_h2d", "equiv_h2d_bad")
name = "p1_eqy_" + case + datetime.datetime.now(datetime.timezone.utc).strftime("_%Y%m%dT%H%M%SZ_") + uuid.uuid4().hex[:7]
out = root / "v2/evidence/runs" / name
out.mkdir()
print(name, flush=True)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=root, text=True).strip()


def linux(path):
    return "/mnt/" + path.drive[0].lower() + path.as_posix()[2:]


launcher = "launch_rc.sh" if case in rc_cases else "launch.sh"
cmd = ["wsl", "-d", "Ubuntu-D", "--", "bash", linux(here / launcher), linux(here), linux(out), case]
meta = dict(commit=git("rev-parse", "HEAD"), dirty=git("status", "--porcelain"),
            command=cmd, input_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                      for p in here.iterdir() if p.suffix in (".py", ".sh", ".eqy")})
receipt = out / "meta.json"
receipt.write_text(json.dumps(meta, indent=2))
meta["exit"] = subprocess.call(cmd)
if (out / "inputs.json").exists():
    meta["input_sha256"].update(json.loads((out / "inputs.json").read_text()))
receipt.write_text(json.dumps(meta, indent=2))
sys.exit(meta["exit"])
