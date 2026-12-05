"""Tool doctor (E02): runs each probe for real and records exact stdout/stderr/exit code. Never fakes availability.

Usage: python doctor.py --out ../evidence/doctor/doctor_<date>.json
"""
import argparse
import datetime
import json
import shutil
import subprocess

WSL_DISTRO = "Ubuntu-D"
LIBRELANE_IMAGE_ID = "sha256:62371fe70faeb48f0d9dc142636f9e03729e85e8ad7d72b7a42b4d90a9cb3590"

PROBES = [
    ("git", ["git", "--version"]),
    ("git_branch", ["git", "rev-parse", "--abbrev-ref", "HEAD"]),
    ("git_head", ["git", "rev-parse", "HEAD"]),
    ("git_dirty", ["git", "status", "--porcelain"]),
    ("git_worktrees", ["git", "worktree", "list"]),
    ("python", ["python", "--version"]),
    ("vivado", [r"D:\Xilinx\Vivado\2022.2\bin\vivado.bat", "-version"]),
    ("wsl_list", ["wsl", "-l", "-v"]),
]
WSL_PROBES = [
    ("wsl_iverilog", "iverilog -V 2>&1 | head -1"),
    ("wsl_gcc", "gcc --version | head -1"),
    ("wsl_riscv_gcc", "command -v riscv64-unknown-elf-gcc riscv32-unknown-elf-gcc || echo MISSING"),
    ("wsl_spike", "command -v spike || echo MISSING"),
    ("wsl_verilator", "command -v verilator || echo MISSING"),
    ("wsl_yosys_native", "command -v yosys || echo MISSING"),
    ("wsl_sby", "command -v sby || echo MISSING"),
    ("wsl_smt_solvers", "command -v z3 boolector bitwuzla yices-smt2 || echo MISSING"),
    ("librelane_sta310", f"docker run --rm -v $HOME/fv2_asic:/work {LIBRELANE_IMAGE_ID} /work/tools/sta_fixed_bin/sta -version 2>&1 | tail -1"),
    ("wsl_docker_images", "docker images --no-trunc --format '{{.Repository}}:{{.Tag}} {{.ID}}'"),
    ("librelane_yosys", f"docker run --rm {LIBRELANE_IMAGE_ID} yosys -V 2>&1 | tail -1"),
    ("librelane_openroad", f"docker run --rm {LIBRELANE_IMAGE_ID} openroad -version 2>&1 | tail -1"),
    ("librelane_sby", f"docker run --rm {LIBRELANE_IMAGE_ID} bash -lc 'command -v sby yosys-smtbmc z3 bitwuzla boolector yices-smt2 klayout magic netgen sta || true'"),
]


def run(cmd, timeout=300):
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout)
        dec = lambda b: b.decode("utf-8", "replace").replace("\x00", "")  # noqa: E731
        return dict(cmd=cmd, exit=p.returncode, stdout=dec(p.stdout)[-4000:], stderr=dec(p.stderr)[-4000:])
    except FileNotFoundError as e:
        return dict(cmd=cmd, exit=None, stdout="", stderr=f"NOT FOUND: {e}")
    except subprocess.TimeoutExpired:
        return dict(cmd=cmd, exit=None, stdout="", stderr=f"TIMEOUT {timeout}s")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    res = dict(utc=datetime.datetime.now(datetime.UTC).isoformat(), probes={})
    for name, cmd in PROBES:
        if shutil.which(cmd[0]) is None and not cmd[0].endswith(".bat"):
            res["probes"][name] = dict(cmd=cmd, exit=None, stdout="", stderr="NOT ON PATH")
        else:
            res["probes"][name] = run(cmd)
    for name, sh in WSL_PROBES:
        res["probes"][name] = run(["wsl", "-d", WSL_DISTRO, "--", "bash", "-c", sh], timeout=600)
    json.dump(res, open(a.out, "w"), indent=1)
    for k, v in res["probes"].items():
        first = (v["stdout"].strip() or v["stderr"].strip()).splitlines()
        print(f"{k:22s} exit={v['exit']!s:5s} {first[-1][:110] if first else ''}")


if __name__ == "__main__":
    main()
