#!/usr/bin/env python3
"""H2T IRQ self-test on the PYNQ-Z2 (Python 3.6 compatible; run ON the board as root). Records raw receipts only.

  python3 board_irq_host.py <fv2.bit> <imem.hex> <receipt.json>

Procedure (v2/verify/h2t/RESULTS_H2T6.md, "For a later board run"): load the overlay, hold the SoC in reset and clear
(CTRL=2), boot imem.hex at 0 and zero DMEM (4096 words) and scratch (1024 words), release (CTRL=1), push one zero word
to IN_DATA, drain OUT_DATA until the core halts or 5 s pass, then read STAT (halt cause in bits 23:16), the hardware
CRC/count, cycles and PSTAT. The SIM reference (h2t6_irq): one output word 0x600d0007, CRC 448ff8b0, HALT cause 9
(EBREAK), 1,236 cycles. The PC judges the receipt; this script judges nothing.
"""
import json
import socket
import struct
import sys
import time
import zlib

sys.path.insert(0, ".")
import fv2_host as H  # noqa: E402  (the G8 host, same directory: register map, PL access, sha256)


def main():
    bit, imem_p, out_p = sys.argv[1:4]
    from pynq import Overlay
    t0 = time.time()
    Overlay(bit)
    t_ovl = time.time() - t0
    try:
        from pynq.ps import Clocks
        fclk0 = float(Clocks.fclk0_mhz)
    except Exception as e:
        fclk0 = "unavailable: %s" % e
    pl = H.PL()
    imem = H.hexwords(imem_p)
    r = dict(t="irq_selftest", time=time.strftime("%Y-%m-%dT%H:%M:%S%z"), host=socket.gethostname(),
             sha256=dict(bit=H.sha256(bit), imem=H.sha256(imem_p), host=H.sha256(__file__), fv2_host=H.sha256(H.__file__)),
             overlay_s=round(t_ovl, 3), fclk0_mhz=fclk0,
             regs=dict(id="%08x" % pl.rd(H.ID), cand="%08x" % pl.rd(H.CAND), params="%08x" % pl.rd(H.PARAMS)))
    pl.wr(H.CTRL, 2)
    for k, w in enumerate(imem):
        pl.wr(H.BOOT_ADDR, 4 * k); pl.wr(H.BOOT_DATA, w)
    for k in range(4096):
        pl.wr(H.BOOT_ADDR, 0x10000000 + 4 * k); pl.wr(H.BOOT_DATA, 0)
    for k in range(1024):
        pl.wr(H.BOOT_ADDR, 0x10010000 + 4 * k); pl.wr(H.BOOT_DATA, 0)
    r["boot_status"] = "%08x" % pl.rd(H.STAT)
    pl.wr(H.CTRL, 1)
    pl.wr(H.IN_DATA, 0)
    words, crc, t1, st = [], 0, time.time(), 0
    while time.time() - t1 < 5.0:
        for _ in range(pl.rd(H.OUT_LEVEL)):
            pl.rd(H.OUT_TS); w = pl.rd(H.OUT_DATA)
            words.append(w); crc = zlib.crc32(struct.pack("<I", w), crc)
        st = pl.rd(H.STAT)
        if st & 0x1 and not pl.rd(H.OUT_LEVEL):
            break
    lo = pl.rd(H.CYC_LO); hi = pl.rd(H.CYC_HI)
    r.update(words=["%08x" % w for w in words], host_crc="%08x" % crc, hw_crc="%08x" % pl.rd(H.OUT_CRC),
             hw_count=pl.rd(H.OUT_COUNT), hw_consumed=pl.rd(H.IN_CONSUMED), hw_cycles=(hi << 32) | lo,
             status="%08x" % st, halted=bool(st & 1), halt_cause=(st >> 16) & 0xFF,
             program_status="%08x" % pl.rd(H.PSTAT), wall_s=round(time.time() - t1, 3))
    pl.wr(H.CTRL, 0)
    open(out_p, "w").write(json.dumps(r, indent=1) + "\n")
    print(json.dumps({k: r[k] for k in ("words", "hw_crc", "hw_cycles", "halt_cause", "status", "fclk0_mhz")}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
