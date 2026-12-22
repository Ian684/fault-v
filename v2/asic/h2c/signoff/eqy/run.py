"""Windows launcher. Run from the worktree with the shared venv."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import uuid

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]


def linux(path):
    return "/mnt/" + path.drive[0].lower() + path.as_posix()[2:]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("case", choices=["h2c_rtl", "h2c_rtl_bad", "rtl", "rtl_bad", "route", "route_bad"],
                        help="rtl/rtl_bad: register-correspondence CEC (rc_h2c.py); h2c_*: old induction flow")
    parser.add_argument("--netlist", required=True, help="path relative to ~/fv2_asic or under /work/")
    args = parser.parse_args()
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "v2/evidence/runs" / f"p1_eqy_{args.case}_{stamp}_{uuid.uuid4().hex[:7]}"
    cmd = ["wsl", "-d", "Ubuntu-D", "--", "bash", linux(HERE / "launch.sh"),
           linux(HERE), linux(out), args.netlist, args.case]
    if args.case in ("rtl", "rtl_bad", "route", "route_bad"):
        cmd = cmd[:5] + [linux(HERE / "launch_rc.sh"), linux(HERE), linux(out), args.case, args.netlist]
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
              for p in HERE.iterdir() if p.suffix in (".py", ".sh", ".json")}
    hashes["rc_cec.py"] = hashlib.sha256((ROOT / "v2/asic/h2/signoff/eqy/rc_cec.py").read_bytes()).hexdigest()
    meta = dict(commit=git("rev-parse", "HEAD"), dirty=git("status", "--porcelain"),
                command=cmd, input_sha256=hashes)
    out.mkdir(parents=True)
    print(out, flush=True)
    receipt = out / "meta.json"
    receipt.write_text(json.dumps(meta, indent=2))
    meta["exit"] = subprocess.call(cmd)
    if (out / "inputs.json").exists():
        hashes.update(json.loads((out / "inputs.json").read_text()))
    receipt.write_text(json.dumps(meta, indent=2))
    return meta["exit"]


if __name__ == "__main__":
    raise SystemExit(main())
