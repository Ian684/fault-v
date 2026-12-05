"""G8: self-test of verify_receipts.py (NOT board evidence). Receipts are built from a board-testbench SIMULATION
(verify/soc/work_g8b_sp: tb_board through the AXI payload, speech flat, 4 hops) in the exact format fv2_host.py
writes, with host="SIMULATION-SELFTEST". The verifier must PASS the faithful receipts and FAIL every tampered copy:
one logit changed, one class changed, hardware CRC changed, a hop dropped, wrong bit identity, missing end record.
  python test_verify_receipts.py   -> prints one line per case and ALL PASS / FAILED
"""
import copy
import json
import os
import re
import subprocess
import sys
import tempfile
import zlib

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(os.path.dirname(HERE))
W = os.path.join(V2, "verify", "soc", "work_g8b_sp")
SPS = r"E:\Codex\Fault_V2_Diamond\data\derived\speech_tune_stream.npy"
MODEL = "models/speech_pilot/kws10_c/model_flat_s1.json"


def main():
    hop, K, n = 256, None, 4
    outs = [(int(c), int(v, 16)) for c, v in re.findall(r"^OUT (\d+) ([0-9a-f]+)", open(os.path.join(W, "soc.log")).read(), re.M)]
    K = len(outs) // n - 2
    d = tempfile.mkdtemp(prefix="g8_vr_")
    x = np.load(SPS).astype(np.int8)[: n * hop]
    open(os.path.join(d, "stream.bin"), "wb").write(x.tobytes())
    job = dict(bit="fv2.bit", hwh="fv2.hwh", imem="imem.hex", dmem="dmem.hex", scratch="scratch.hex",
               stream="stream.bin", hop=hop, K=K, segments=[[0, n]])
    json.dump(job, open(os.path.join(d, "job.json"), "w"))
    sha = {k: "%064x" % i for i, k in enumerate(("bit", "hwh", "imem", "dmem", "scratch"))}
    import hashlib
    sha["stream"] = hashlib.sha256(open(os.path.join(d, "stream.bin"), "rb").read()).hexdigest()
    json.dump(dict(tag="selftest", model=MODEL, sha256=sha), open(os.path.join(d, "manifest.json"), "w"))
    crc = 0
    for _, v in outs:
        crc = zlib.crc32(v.to_bytes(4, "little"), crc)
    good = [dict(t="begin", time="sim", host="SIMULATION-SELFTEST", job=job, sha256=sha, regs=dict(id=0xF2B00100, cand=2, params=0)),
            dict(t="mmio_check", ok=True, in_pushed=1, in_level=1)]
    for i in range(n):
        ch = outs[i * (K + 2):(i + 1) * (K + 2)]
        good.append(dict(t="hop", rep=0, seg=0, start_hop=0, stamp=ch[0][0], words=["%08x" % v for _, v in ch]))
    good.append(dict(t="seg_end", rep=0, seg=0, start_hop=0, hops=n, boot_ok=True, sent_words=n * hop // 4,
                     drained_words=len(outs), partial=[], host_crc="%08x" % crc, hw_crc="%08x" % crc,
                     hw_count=len(outs), hw_consumed=n * hop // 4, status="00000101", error=None))
    good.append(dict(t="end", ok=True))

    def tamper(f):
        r = copy.deepcopy(good); f(r); return r

    def bump(r, hi, wi):
        w = r[2 + hi]["words"]; w[wi] = "%08x" % ((int(w[wi], 16) + 1) & 0xFFFFFFFF)

    cases = [("faithful", good, "PASS"),
             ("logit+1", tamper(lambda r: bump(r, 2, 3)), "FAIL"),
             ("class+1", tamper(lambda r: bump(r, 1, K + 1)), "FAIL"),
             ("hw_crc", tamper(lambda r: r[-2].update(hw_crc="00000000")), "FAIL"),
             ("hop_dropped", tamper(lambda r: r.pop(4)), "FAIL"),
             ("mmio_check", tamper(lambda r: r[1].update(ok=False, in_pushed=5, in_level=5)), "FAIL"),
             ("bit_identity", tamper(lambda r: r[0]["sha256"].update(bit="f" * 64)), "FAIL"),
             ("no_end", tamper(lambda r: r.pop()), "FAIL")]
    allok = True
    for name, rec, want in cases:
        rp = os.path.join(d, f"{name}.jsonl"); sp = os.path.join(d, f"{name}.sum.json")
        open(rp, "w").write("\n".join(json.dumps(l) for l in rec) + "\n")
        subprocess.run([sys.executable, os.path.join(HERE, "verify_receipts.py"), d, rp, sp], capture_output=True, text=True)
        got = json.load(open(sp))["verdict"]
        ok = got == want
        allok &= ok
        print(f"{name}: verifier {got}, expected {want} -> {'ok' if ok else 'WRONG'}")
    print("ALL PASS" if allok else "FAILED")
    return 0 if allok else 1


if __name__ == "__main__":
    sys.exit(main())
