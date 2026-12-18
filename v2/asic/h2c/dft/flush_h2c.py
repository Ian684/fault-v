"""PRESILICON P4: H2C scan-chain flush test (copy of v2/asic/h2d/flush_h2d.py) (zero-delay gate-level, xsim).
Usage (repo root): ../venv/Scripts/python.exe -B v2/asic/h2c/dft/flush_h2c.py
Reads the scan netlist ~/fv2_asic/ppa/h2c_dft/scan_8/h2c_scan.nl.v (run_scan_h2c.sh 8) through \\\\wsl.localhost."""
import hashlib, json, re, subprocess, sys, tempfile
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

HERE = Path(__file__).resolve().parent
V2 = HERE.parents[2]
ROOT = V2.parent
SRC = ROOT.parent / "gls_inputs_so2"
NET = Path(r"\\wsl.localhost\Ubuntu-D\home\anton\fv2_asic\ppa\h2c_dft\scan_8\h2c_scan.nl.v")
VIV = Path("D:/Xilinx/Vivado/2022.2/bin")
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
git = lambda *a: subprocess.check_output(["git", *a], cwd=ROOT, text=True).strip()
stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
out = V2 / "evidence/runs" / f"p4_h2c_scan_flush_{stamp}_{uuid4().hex[:6]}"
out.mkdir(parents=True)
print(out, flush=True)
model = next(SRC.glob("*sim_model.v"))
meta = dict(commit=git("rev-parse", "HEAD"), dirty=git("status", "--porcelain", "--", "v2/asic/h2c"),
            command=subprocess.list2cmdline([sys.executable, "-B", *sys.argv]), evidence="SIM",
            hashes={str(p): sha(p) for p in (NET, HERE / "tb_flush_h2c.sv", Path(__file__), model,
                                             SRC / "primitives.v", SRC / "sky130_fd_sc_hd.v")})
with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
    work = Path(tmp)
    for m in ("primitives.v", "sky130_fd_sc_hd.v"):
        (work / m).write_text((SRC / m).read_text().replace("`default_nettype none", "`default_nettype wire"))
    steps = [("xvlog", "-d", "FUNCTIONAL", "-d", "UNIT_DELAY", "primitives.v", "sky130_fd_sc_hd.v", model, NET),
             ("xvlog", "--sv", HERE / "tb_flush_h2c.sv"),
             ("xelab", "tb_flush", "-s", "flush", "--timescale", "1ns/1ps"),
             ("xsim", "flush", "-runall")]
    for i, (tool, *args) in enumerate(steps):
        with (out / f"{i}_{tool}.log").open("wb") as f:
            subprocess.run([str(VIV / (tool + ".bat")), *map(str, args)], cwd=work, stdout=f, stderr=subprocess.STDOUT,
                           check=True)
    rows = [line.split() for line in (work / "flush.txt").read_text().splitlines()]
si = [r[1][::-1] for r in rows]          # index k = scan_in_k
so = [r[2][::-1] for r in rows]
chains = {}
for k in range(8):
    # Row t holds the scan_in value clocked in at the edge before it and scan_out after that edge, so a chain of
    # length L shows so[t] == si[t - (L - 1)].
    lengths = [L for L in range(1, 2000)
               if all(so[t][k] == si[t - L + 1][k] for t in range(L - 1, len(rows)))]
    unknown = sum(1 for t in range(len(rows)) if so[t][k] not in "01")
    chains[k] = dict(length=lengths[0] if lengths else None, matches=len(lengths), x_cycles_at_start=unknown,
                     checked_bits=len(rows) - (lengths[0] if lengths else 0))
total = sum(c["length"] or 0 for c in chains.values())
ok = all(c["length"] and c["matches"] == 1 for c in chains.values()) and total == int(__import__("os").environ.get("H2C_FLOPS", "11334"))
meta.update(cycles=len(rows), chains=chains, total_flops=total, verdict="PASS" if ok else "FAIL")
(out / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
print(json.dumps(dict(chains=chains, total=total, verdict=meta["verdict"])))
sys.exit(not ok)
