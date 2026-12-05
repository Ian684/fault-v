"""G8: dry run of fv2_host.py on the PC (NOT board evidence). /dev/mem and pynq.Overlay are replaced by a behavioural
model of the fv2_board_impl register map (FIFOs, boot port, CTRL clear/run, CRC/count receipts); the model's SoC
produces each hop's result with the oracle once HOP/4 input words are in. This exercises the host's control flow
(reset + boot per segment, flow control, draining, receipts) and its receipt format end to end through
verify_receipts.py. A second run injects a sticky output overflow and must be reported as a failed segment. A third run repeats the job
(--repeat=2): every window of the second pass must be counted as a replay, not as a new distinct window.
  python test_host_dryrun.py <bundle_dir>
"""
import collections
import json
import os
import struct
import subprocess
import sys
import types
import zlib

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(V2, "reference"))
sys.path.insert(0, HERE)
from oracle import Oracle  # noqa: E402


class FakePL:
    def __init__(self, model, x, hop, K, inject=None):
        self.o, self.x, self.hop, self.K, self.inject = Oracle(model), x, hop, K, inject
        self.run = False; self.base = 0; self.clear()

    def clear(self):
        self.inq, self.outq = collections.deque(), collections.deque()
        self.crc, self.count, self.consumed, self.pushed, self.cyc, self.h, self.sticky = 0, 0, 0, 0, 0, 0, 0
        self.seg_words = []

    def rd(self, a):
        self._step()
        if a == 0x04:
            return (len(self.outq) > 0) << 3 | self.sticky | (self.run << 8)
        return {0x14: len(self.inq), 0x18: self.outq[0][0] if self.outq else 0,
                0x20: len(self.outq), 0x24: self.cyc & 0xFFFFFFFF, 0x28: self.cyc >> 32, 0x2C: self.crc,
                0x30: self.count, 0x34: self.consumed, 0x38: 0, 0x3C: 0xF2B00100, 0x40: 2, 0x44: 0, 0x48: 0,
                0x4C: self.pushed}.get(a) if a != 0x1C else (self.outq.popleft()[1] if self.outq else 0xDEAD0000)

    def wr(self, a, v):
        if a == 0x00:
            self.run = bool(v & 1)
            if v & 2:
                self.clear()
        elif a == 0x10:
            if len(self.inq) >= 512:
                self.sticky |= 0x20
            else:
                for _ in range(5 if self.inject == "mmio5" else 1):  # mmio5: the board's struct-memcpy fault
                    self.inq.append(v); self.pushed += 1

    def _step(self):
        hw = self.hop // 4
        if not self.run or len(self.inq) < hw:
            return
        for _ in range(hw):
            self.seg_words.append(self.inq.popleft()); self.consumed += 1
        raw = np.frombuffer(struct.pack("<%dI" % len(self.seg_words), *self.seg_words), dtype=np.int8).astype(np.int64)
        t_end = self.h * self.hop + self.hop - 1
        ref = self.o.window(raw[:t_end + 1], t_end)
        words = [0xF2000000 | self.h] + [int(z) & 0xFFFFFFFF for z in ref["logits"]] + [int(ref["cls"])]
        self.cyc += 21000
        for w in words:
            if len(self.outq) >= 256 or (self.inject == "overflow" and self.h == 1):
                self.sticky |= 0x40
            else:
                self.outq.append((self.cyc & 0xFFFFFFFF, w))
            self.crc = zlib.crc32(w.to_bytes(4, "little"), self.crc)
            self.count += 1
        self.h += 1


def run(bdir, tag, inject=None, extra=()):
    import fv2_host
    job = json.load(open(os.path.join(bdir, "job.json")))
    man = json.load(open(os.path.join(bdir, "manifest.json")))
    model = json.load(open(os.path.join(V2, man["model"])))
    x = np.frombuffer(open(os.path.join(bdir, job["stream"]), "rb").read(), dtype=np.int8)
    pl = FakePL(model, x, job["hop"], job["K"], inject)
    fv2_host.PL = lambda: pl
    sys.modules["pynq"] = types.SimpleNamespace(Overlay=lambda p: None)
    sys.modules["pynq.ps"] = types.SimpleNamespace(Clocks=types.SimpleNamespace(fclk0_mhz="DRYRUN"))
    rp = os.path.join(bdir, f"dryrun_{tag}.jsonl"); sp = os.path.join(bdir, f"dryrun_{tag}.sum.json")
    if os.path.exists(rp):
        os.remove(rp)
    sys.argv = ["fv2_host.py", os.path.join(bdir, "job.json"), rp] + list(extra)
    fv2_host.main()
    r = subprocess.run([sys.executable, os.path.join(HERE, "verify_receipts.py"), bdir, rp, sp], capture_output=True, text=True)
    return json.load(open(sp))


def main():
    bdir = sys.argv[1]
    a = run(bdir, "clean")
    b = run(bdir, "overflow", "overflow")
    c = run(bdir, "repeat", extra=["--repeat=2"])
    d = run(bdir, "mmio5", "mmio5")
    ok = (a["verdict"] == "PASS" and b["verdict"] == "FAIL" and c["verdict"] == "PASS" and d["verdict"] == "FAIL"
          and d["windows"] == 0
          and c["windows"] == 2 * a["windows"] and c["replays"] == a["windows"] and c["distinct_windows"] == a["windows"])
    print("clean:", a["verdict"], a["windows"], "windows", a["segments_ok"], "/", a["segments"], "segments")
    print("injected out-overflow:", b["verdict"], b["errors"][:2])
    print("repeat=2:", c["verdict"], c["windows"], "windows,", c["distinct_windows"], "distinct,", c["replays"], "replays")
    print("injected 5-push MMIO:", d["verdict"], d["errors"][:2])
    print("ALL PASS" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
