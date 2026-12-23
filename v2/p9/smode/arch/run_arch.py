"""The Sv32, Svade, Svbare and PMP-with-S-mode programs of riscv-arch-test on the S-mode variant, compared with Spike.
  python3 -I run_arch.py <riscv-arch-test> <spike> <source folder of verilator_copy> <work> [name part]        (WSL)
Each program is built once in signature mode; the same ELF file runs on Spike and on the core, and the two signatures must be equal. The
framework itself uses Sail for the expected values; it is not installed here. rvmodel_macros.h is used on both sides instead of sail_macros.h."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
suite, spike, src, work = map(Path, sys.argv[1:5])
part = sys.argv[5] if len(sys.argv) > 5 else ""
OTHER = re.compile(r"_H|Zaamo|Zalrsc|Zicbo|Svadu|sbe")           # extensions that the variant does not have
ASID = ("Sv_Sm_sv32_satp_access_Mmode-00", "Sv_sv32_satp_access_Smode-00")
CC = ["riscv64-unknown-elf-gcc", "-nostdlib", "-nostartfiles", "-static", "-mcmodel=medany", "-Wl,--defsym=__stack_size=128", "-march=rv32im_zicsr_zifencei", "-mabi=ilp32"]


def tests():
    out = []
    for folder, pattern in (("Sv", r"sv32|Sv_Sm_sv_"), ("Svade", "sv32"), ("Svbare", ""), ("PMP", r"PMP_S_")):
        out += [t for t in sorted((suite / "tests/priv" / folder).glob("*.S")) if re.search(pattern, t.name) and not OTHER.search(t.name)]
    return [t for t in out if part in t.name]


def run(cmd, **k):
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **k)


def one(t):
    d = work / t.stem
    d.mkdir()
    r = {"sha256": hashlib.sha256(t.read_bytes()).hexdigest(), "pass": False}
    p = run([*CC, "-T", HERE / "link.ld", f"-I{HERE}", f"-I{work / 'env'}", "-DSIGNATURE", "-DXLEN=32", "-DTEST_FLEN=0", f'-DTEST_FILE="{t.name}"', "-o", d / "t.elf", t])
    if p.returncode:
        return t.stem, dict(r, result="does not build", log=p.stderr[-400:])
    at = {n: v for v, _, n in (x.split() for x in run(["riscv64-unknown-elf-nm", d / "t.elf"]).stdout.splitlines() if len(x.split()) == 3)}
    run(["riscv64-unknown-elf-objcopy", "-O", "binary", "--gap-fill", "0", d / "t.elf", d / "t.bin"])
    p = run([spike, "--instructions=20000000", "--isa=rv32im_zicsr_zifencei_zicntr_svade", "--priv=msu", "--pmpregions=16", "-m0x80000000:0x800000",
             f"+signature={d / 'spike.sig'}", "+signature-granularity=4", d / "t.elf"], timeout=100)
    r["spike"] = p.returncode
    p = run([work / "sim/obj_dir/cosim", d / "t.bin", at["tohost"], at["begin_signature"], at["end_signature"], d / "core.sig", 7], timeout=100)
    r.update(json.loads(p.stdout) if p.stdout else {"error": p.stderr[-300:]})
    if (d / "spike.sig").exists() and (d / "core.sig").exists():
        a, b = (d / "spike.sig").read_text().split(), (d / "core.sig").read_text().split()
        diff = [i for i in range(max(len(a), len(b))) if a[i:i + 1] != b[i:i + 1]]
        if t.stem in ASID:                                       # Spike keeps the 9 bits of satp.ASID, the variant has none (allowed): equal without them
            asid = [i for i in diff if a[i:i + 1] and b[i:i + 1] and int(a[i], 16) & ~0x7fc00000 == int(b[i], 16)]
            r["words that differ in satp.ASID only"] = len(asid)
            diff = [i for i in diff if i not in asid]
        r.update(words=len(a), written=sum(v != "deadbeef" for v in a), different=len(diff), first=[(i, a[i:i + 1], b[i:i + 1]) for i in diff[:6]])
        r["pass"] = not diff and r["spike"] == 0 and r.get("end") == 1
    return t.stem, r


shutil.rmtree(work, ignore_errors=True)
work.mkdir(parents=True)
shutil.copytree(suite / "tests/env", work / "env")
(work / "env/sail_macros.h").write_text("#define SAIL_MTIMECMP_ADDRESS 0x807ffff0\n")      # neither side has a timer to park: end of the memory
b = run(["bash", HERE.parents[1] / "cosim/build.sh", src, work / "sim", "+define+P9_SMODE", "-GDMEM_BASE=32'h80000000", "-GDMEM_BYTES=32'h800000"], env=dict(os.environ, BENCH=str(HERE / "arch_tb.cpp")))
if b.returncode:
    sys.exit(b.stdout + b.stderr)
with ThreadPoolExecutor(12) as pool:
    out = dict(pool.map(one, tests()))
res = {"riscv-arch-test": run(["git", "-C", suite, "rev-parse", "HEAD"]).stdout.strip(), "spike sha256": hashlib.sha256(spike.read_bytes()).hexdigest(),
       "tests": out, "passed": sum(v["pass"] for v in out.values()), "count": len(out)}
res["pass"] = res["count"] > 0 and res["passed"] == res["count"]
(work / "arch.json").write_text(json.dumps(res, indent=1))
for k, v in out.items():
    if not v["pass"]:
        print(k, str({a: b for a, b in v.items() if a != "sha256"})[:500])
print(res["passed"], "of", res["count"])
