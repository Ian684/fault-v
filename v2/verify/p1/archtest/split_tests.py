"""Split an oversized riscv-arch-test source into k parts that fit the 16 KiB H2 IMEM (P1, 7 tests NOT_RUN on 2026-12-11).
Each part keeps every line outside the inst_N blocks (header, RVTEST_SIGBASE lines, halt, data and signature sections)
and only a contiguous share of the inst_N blocks. Signature offsets are absolute per SIGBASE, so the words of omitted
blocks stay at their 0xdeadbeef fill on both the DUT and Spike; every block runs in exactly one part.
usage: python3 split_tests.py <src.S> <k> <out dir>   -> <out>/<name>_pK/<name>_pK.S
       python3 split_tests.py <src.S> count               -> number of inst blocks
       python3 split_tests.py <src.S> range <lo> <hi> <out dir> -> <out>/<name>_b<lo>-<hi>/<name>_b<lo>-<hi>.S (blocks lo..hi)
"""
import os, re, sys
src = sys.argv[1]
lines = open(src).read().split("\n")
blocks, cur, frame = [], None, []          # frame: list of (line or ('B', idx))
for ln in lines:
    if re.match(r"^inst_\d+:", ln):
        cur = [ln]; blocks.append(cur); frame.append(("B", len(blocks) - 1)); continue
    if cur is not None and (ln.startswith("RVTEST_SIGBASE") or ln.startswith("#endif") or ln.startswith("RVTEST_CODE_END")):
        cur = None
    if cur is not None:
        cur.append(ln)
    else:
        frame.append(ln)
n = len(blocks); name = os.path.basename(src)[:-2]
def emit(keep, tag, out):
    body = []
    for f in frame:
        if isinstance(f, tuple):
            if f[1] in keep:
                body += blocks[f[1]]
        else:
            body.append(f)
    d = os.path.join(out, f"{name}_{tag}"); os.makedirs(d, exist_ok=True)
    open(os.path.join(d, f"{name}_{tag}.S"), "w").write("\n".join(body))
if sys.argv[2] == "count":
    print(n); sys.exit()
if sys.argv[2] == "range":
    lo, hi = int(sys.argv[3]), int(sys.argv[4]); emit(set(range(lo, hi + 1)), f"b{lo}-{hi}", sys.argv[5]); sys.exit()
k, out = int(sys.argv[2]), sys.argv[3]
for p in range(k):
    keep = set(range(p * n // k, (p + 1) * n // k))
    body = []
    for f in frame:
        if isinstance(f, tuple):
            if f[1] in keep:
                body += blocks[f[1]]
        else:
            body.append(f)
    d = os.path.join(out, f"{name}_p{p}"); os.makedirs(d, exist_ok=True)
    open(os.path.join(d, f"{name}_p{p}.S"), "w").write("\n".join(body))
    print(f"{name}_p{p} blocks {min(keep)}..{max(keep)} of {n}")
