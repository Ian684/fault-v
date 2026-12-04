"""G3 (E19): directed CPU cases on the Zmmul RTL, checked against the independent ISS (reference/iss_rv32.py).

  python directed.py <rtl_dir>

Cases (each ends in EBREAK unless it is meant to trap):
  div_*/rem_*   DIV, DIVU, REM, REMU (funct7=1, funct3 4..7) are NOT in Zmmul: must halt ILLEGAL (cause 1) at that pc,
                with the full commit trace before it identical to the ISS.
  mul_x0        MUL/MULH/MULHSU/MULHU with rd = x0: x0 must stay 0.
  mul_chain     back-to-back dependent MULs and a load-use of a MUL result stored to DMEM.
  mul_extremes  0x80000000 * 0x80000000, -1 * -1, 0x7FFFFFFF * 0x80000000 for all four ops.
  fence/csr     an unsupported SYSTEM/MISC-MEM encoding must halt ILLEGAL like the 1.0 core (Fault-V has no CSRs).
Writes work_directed/directed_result.json. Evidence class: SIM (RTL) vs ISS.
"""
import json
import os
import sys

from isa_diff import BASE_REG, ISS, compile_rtl, i_type, r_type, run_rtl, HERE, V2, s_type

HALT_ILLEGAL, HALT_EBREAK = 1, 9
EBREAK = 0x00100073


def li(rd, v):
    v &= 0xFFFFFFFF
    hi, lo = (v + 0x800) >> 12 & 0xFFFFF, v & 0xFFF
    return [(hi << 12) | (rd << 7) | 0x37, i_type(lo if lo < 0x800 else lo - 0x1000, rd, 0, rd, 0x13)]


def prologue():
    return [(0x10000 << 12) | (BASE_REG << 7) | 0x37] + li(1, 0x80000000) + li(2, 0xFFFFFFFF) + li(3, 0x7FFFFFFF) + \
        li(4, 12345) + li(6, -7)


def cases():
    out = {}
    for f3, name in [(4, "div"), (5, "divu"), (6, "rem"), (7, "remu")]:
        out[name] = (prologue() + [r_type(1, 6, 4, f3, 10), EBREAK], HALT_ILLEGAL)
    out["mul_x0"] = (prologue() + [r_type(1, 2, 1, f3, 0) for f3 in range(4)] +
                     [r_type(0, 0, 0, 0, 11), EBREAK], HALT_EBREAK)        # add x11, x0, x0 -> must read 0
    chain = prologue() + [r_type(1, 6, 4, 0, 7), r_type(1, 7, 7, 0, 8), r_type(1, 8, 6, 1, 9),
                          s_type(16, 8, BASE_REG, 2), i_type(16, BASE_REG, 2, 12, 0x03), r_type(1, 12, 12, 3, 13), EBREAK]
    out["mul_chain"] = (chain, HALT_EBREAK)
    ext = prologue()
    rd = 14
    for a, b in [(1, 1), (2, 2), (3, 1), (1, 3), (2, 3), (6, 1)]:
        for f3 in range(4):
            ext.append(r_type(1, b, a, f3, rd))
            rd = 14 if rd == 31 else rd + 1
    out["mul_extremes"] = (ext + [EBREAK], HALT_EBREAK)
    out["fence_i"] = (prologue() + [0x0000100F, EBREAK], HALT_ILLEGAL)    # FENCE.I: not implemented
    out["csrrw"] = (prologue() + [0x30001073, EBREAK], HALT_ILLEGAL)      # csrrw x0, mstatus, x0: no CSRs
    return out


def main(rtl):
    work = os.path.join(HERE, "work_directed")
    compile_rtl(os.path.abspath(rtl), work)
    res, ok_all = {}, True
    for name, (prog, want_halt) in cases().items():
        iss = ISS(prog).run()
        exp = [(pc, ins, rd, v) for pc, ins, rd, v, _ in iss.trace if ins != EBREAK]
        tr, mem, halt, to = run_rtl(work, prog)
        exp_mem = {k: int.from_bytes(iss.dmem[4 * k:4 * k + 4], "little") for k in range(64)}
        iss_halt = {"illegal": HALT_ILLEGAL, "ebreak": HALT_EBREAK}.get(iss.halt_cause)
        ok = (not to) and tr == exp and mem == exp_mem and halt == want_halt and iss_halt == want_halt
        ok_all &= ok
        res[name] = dict(ok=ok, rtl_halt=halt, iss_halt=iss.halt_cause, want=want_halt, retired=len(tr),
                         trace_equal=tr == exp, mem_equal=mem == exp_mem, timeout=to)
    res = dict(cases=res, rtl=os.path.relpath(rtl, V2), verdict="PASS" if ok_all else "FAIL")
    json.dump(res, open(os.path.join(work, "directed_result.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
