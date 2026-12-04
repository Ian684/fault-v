"""G3 (E17/E18/E19): random-program ISA differential test, RTL commit trace vs the independent ISS (reference/iss_rv32.py).

  python isa_diff.py <rtl_dir> <n_programs> <seed> [--no-mul]
<rtl_dir>: final/design/rtl (1.0, use --no-mul: MUL must be ILLEGAL there) or v2/rtl/v1_zmmul (Zmmul).
Programs: register init, random R/I ALU ops (+ MUL/MULH/MULHSU/MULHU), LUI/AUIPC, aligned byte/half/word loads and
stores into DMEM, forward branches and JALs, x0 writes, ending with EBREAK. Compares every retired (pc, insn, rd,
value) and the final 64 DMEM words. Writes a JSON summary next to the logs. Evidence class: SIM (RTL) vs ISS.
"""
import json
import os
import random
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(os.path.dirname(HERE))
REPO = os.path.dirname(V2)
sys.path.insert(0, os.path.join(V2, "reference"))
from iss_rv32 import ISS  # noqa: E402

VIV = r"D:\Xilinx\Vivado\2022.2\bin"
BASE_REG = 5   # x5 holds the DMEM base


def r_type(f7, rs2, rs1, f3, rd, op=0x33):
    return (f7 << 25) | (rs2 << 20) | (rs1 << 15) | (f3 << 12) | (rd << 7) | op


def i_type(imm, rs1, f3, rd, op):
    return ((imm & 0xFFF) << 20) | (rs1 << 15) | (f3 << 12) | (rd << 7) | op


def s_type(imm, rs2, rs1, f3):
    return (((imm >> 5) & 0x7F) << 25) | (rs2 << 20) | (rs1 << 15) | (f3 << 12) | ((imm & 31) << 7) | 0x23


def b_type(imm, rs2, rs1, f3):
    return (((imm >> 12) & 1) << 31) | (((imm >> 5) & 63) << 25) | (rs2 << 20) | (rs1 << 15) | (f3 << 12) | \
        (((imm >> 1) & 15) << 8) | (((imm >> 11) & 1) << 7) | 0x63


def j_type(imm, rd):
    return (((imm >> 20) & 1) << 31) | (((imm >> 1) & 1023) << 21) | (((imm >> 11) & 1) << 20) | \
        (((imm >> 12) & 255) << 12) | (rd << 7) | 0x6F


def gen(rng, n, mul):
    prog = [(0x10000 << 12) | (BASE_REG << 7) | 0x37]   # lui x5, 0x10000
    for r in range(1, 32):
        if r == BASE_REG:
            continue
        v = rng.getrandbits(32)
        if rng.random() < 0.3:
            v = rng.choice([0, 1, 0xFFFFFFFF, 0x80000000, 0x7FFFFFFF, 0xFFFF, 0x8000])
        hi, lo = (v + 0x800) >> 12 & 0xFFFFF, v & 0xFFF
        prog += [(hi << 12) | (r << 7) | 0x37, i_type(lo if lo < 0x800 else lo - 0x1000, r, 0, r, 0x13)]
    regs = [r for r in range(0, 32) if r != BASE_REG]
    i = 0
    while i < n:
        k = rng.random()
        rd, rs1, rs2 = rng.choice(regs), rng.choice(regs), rng.choice(regs)
        if k < 0.30:
            f7, f3 = rng.choice([(0, 0), (0x20, 0), (0, 1), (0, 2), (0, 3), (0, 4), (0, 5), (0x20, 5), (0, 6), (0, 7)])
            prog.append(r_type(f7, rs2, rs1, f3, rd))
        elif k < 0.45 and mul:
            prog.append(r_type(1, rs2, rs1, rng.randrange(4), rd))
        elif k < 0.62:
            f3 = rng.choice([0, 2, 3, 4, 6, 7, 1, 5, 5])
            if f3 in (1, 5):
                f7 = 0x20 if (f3 == 5 and rng.random() < 0.5) else 0
                prog.append(i_type((f7 << 5) | rng.randrange(32), rs1, f3, rd, 0x13))
            else:
                prog.append(i_type(rng.randrange(-2048, 2048), rs1, f3, rd, 0x13))
        elif k < 0.67:
            prog.append((rng.getrandbits(20) << 12) | (rd << 7) | rng.choice([0x37, 0x17]))
        elif k < 0.80:
            f3, n_b = rng.choice([(0, 1), (1, 2), (2, 4), (4, 1), (5, 2)])
            prog.append(i_type(rng.randrange(0, 256 // n_b) * n_b, BASE_REG, f3, rd, 0x03))
        elif k < 0.92:
            f3, n_b = rng.choice([(0, 1), (1, 2), (2, 4)])
            prog.append(s_type(rng.randrange(0, 256 // n_b) * n_b, rs2, BASE_REG, f3))
        elif k < 0.97:
            prog.append(b_type(4 * rng.randint(2, 4), rs2, rs1, rng.choice([0, 1, 4, 5, 6, 7])))
        else:
            prog.append(j_type(4 * rng.randint(2, 3), rd))
        i += 1
    prog += [0x00000013] * 4 + [0x00100073]
    return prog


def compile_rtl(rtl, work):
    os.makedirs(work, exist_ok=True)
    order = ["fault_v_pkg.sv", "a_stream_pkg.sv"]
    files = [os.path.join(rtl, f) for f in order] + sorted(
        os.path.join(rtl, f) for f in os.listdir(rtl) if f.endswith(".sv") and f not in order)
    files += [os.path.join(REPO, "final", "design", "macros", "model.v"), os.path.join(HERE, "tb_trace.sv")]
    for cmd in ([os.path.join(VIV, "xvlog.bat"), "--sv"] + files, [os.path.join(VIV, "xelab.bat"), "tb_trace", "-s", "tb_trace", "--debug", "off"]):
        r = subprocess.run(cmd, cwd=work, capture_output=True, text=True)
        if r.returncode:
            raise SystemExit("build failed:\n" + r.stdout[-3000:])


def run_rtl(work, prog):
    open(os.path.join(work, "prog.hex"), "w").write("\n".join(f"{w:08x}" for w in prog) + "\n")
    open(os.path.join(work, "trace_args.txt"), "w").write(f"prog.hex {len(prog)}\n")
    log = os.path.join(work, "trace.log")
    subprocess.run([os.path.join(VIV, "xsim.bat"), "tb_trace", "-runall", "-log", log], cwd=work, capture_output=True)
    txt = open(log).read()
    tr = [(int(a, 16), int(b, 16), int(c), int(d, 16)) for a, b, c, d in re.findall(r"^T ([0-9a-f]+) ([0-9a-f]+) (\d+) ([0-9a-fx]+)", txt, re.M)]
    mem = {int(a): int(b, 16) for a, b in re.findall(r"^M (\d+) ([0-9a-f]+)", txt, re.M)}
    halt = re.search(r"^HALT (\d+)", txt, re.M)
    return tr, mem, (int(halt.group(1)) if halt else None), "TIMEOUT" in txt


def main(rtl, nprog, seed, mul):
    rng = random.Random(seed)
    work = os.path.join(HERE, "work_" + os.path.basename(os.path.normpath(rtl)) + ("" if mul else "_nomul"))
    compile_rtl(os.path.abspath(rtl), work)
    stats = dict(programs=0, retired_compared=0, mul_retired=0, mismatches=0, first_mismatch=None)
    for p in range(nprog):
        prog = gen(rng, 300, mul)
        iss = ISS(prog).run()
        exp = [(pc, ins, rd, v) for pc, ins, rd, v, _ in iss.trace if ins != 0x00100073]
        tr, mem, halt, to = run_rtl(work, prog)
        exp_mem = {k: int.from_bytes(iss.dmem[4 * k:4 * k + 4], "little") for k in range(64)}
        ok = (not to) and tr == exp and mem == exp_mem and halt == 9 and iss.halt_cause == "ebreak"
        stats["programs"] += 1
        stats["retired_compared"] += len(tr)
        stats["mul_retired"] += sum(1 for _, ins, _, _ in tr if ins & 0x7F == 0x33 and ins >> 25 == 1)
        if not ok:
            stats["mismatches"] += 1
            if stats["first_mismatch"] is None:
                idx = next((i for i, (a, b) in enumerate(zip(tr, exp)) if a != b), min(len(tr), len(exp)))
                stats["first_mismatch"] = dict(program=p, index=idx, rtl=tr[idx:idx + 2], iss=exp[idx:idx + 2],
                                               len_rtl=len(tr), len_iss=len(exp), halt=halt, iss_halt=iss.halt_cause,
                                               mem_equal=mem == exp_mem, timeout=to)
    stats.update(rtl=os.path.relpath(rtl, V2), seed=seed, mul=mul,
                 verdict="PASS" if stats["mismatches"] == 0 and stats["programs"] == nprog else "FAIL")
    json.dump(stats, open(os.path.join(work, "isa_diff_result.json"), "w"), indent=1)
    print(json.dumps(stats))


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), "--no-mul" not in sys.argv)
