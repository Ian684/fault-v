#!/usr/bin/env python3
"""Fault-V 2.0 G8 board host (Python 3.6 compatible). Runs ON the PYNQ-Z2 (as root, PYNQ Python) and only drives the board and records raw
receipts; it judges nothing. Correctness is decided later on the PC by verify_receipts.py with the independent oracle.

  sudo python3 fv2_host.py <job.json> <receipts.jsonl> [--max-seconds=S] [--repeat=N]

job.json (made by make_bundle.py): bit/hwh file names, boot images (imem.hex, dmem.hex, scratch.hex), stream file
(int8 samples, raw bytes), hop, K, and segments [[start_hop, n_hops], ...]. Each segment starts from a reset:
hold the SoC in reset + clear (CTRL=2), boot all images, release (CTRL=1), stream n_hops hops from start_hop.

Receipts (one JSON object per line): "begin" (identities, PL registers), one "hop" line per result (raw words in hex,
hardware cycle stamp), "seg_end" per segment (hardware CRC-32 / count / consumed / cycles / status read back, the
host's own CRC-32 over the words it drained, wall time), "end". Failures are recorded, never retried silently.
"""
import hashlib
import json
import mmap
import os
import socket
import struct
import sys
import time
import zlib

BASE, SPAN = 0x43C00000, 0x10000
CTRL, STAT, BOOT_ADDR, BOOT_DATA, IN_DATA, IN_LEVEL = 0x00, 0x04, 0x08, 0x0C, 0x10, 0x14
OUT_TS, OUT_DATA, OUT_LEVEL, CYC_LO, CYC_HI, OUT_CRC = 0x18, 0x1C, 0x20, 0x24, 0x28, 0x2C
OUT_COUNT, IN_CONSUMED, PSTAT, ID, CAND, PARAMS, BUSY, IN_PUSHED = 0x30, 0x34, 0x38, 0x3C, 0x40, 0x44, 0x48, 0x4C
IN_DEPTH = 512


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


class PL:
    """32-bit register access through /dev/mem via a numpy uint32 view (the pynq.MMIO mechanism): one AXI access per
    call. struct.pack_into/unpack_from on the mmap must NOT be used: on the Zynq it is a memcpy that issued 5 AXI
    writes for one 4-byte store (measured on the board, G8 run 20261205T121152Z), and the wrapper ignores WSTRB."""

    def __init__(self):
        import numpy as np
        self.fd = os.open("/dev/mem", os.O_RDWR | os.O_SYNC)
        self.m = mmap.mmap(self.fd, SPAN, mmap.MAP_SHARED, mmap.PROT_READ | mmap.PROT_WRITE, offset=BASE)
        self.a = np.frombuffer(self.m, np.uint32)

    def rd(self, a):
        return int(self.a[a >> 2])

    def wr(self, a, v):
        self.a[a >> 2] = v & 0xFFFFFFFF


def hexwords(p):
    return [int(l, 16) for l in open(p) if l.strip()]


def main():
    job_path, out_path = sys.argv[1], sys.argv[2]
    opt = {a.split("=")[0][2:]: a.split("=")[1] for a in sys.argv[3:] if a.startswith("--")}
    max_s = float(opt.get("max-seconds", 0)) or None
    repeat = int(opt.get("repeat", 1))
    d = os.path.dirname(os.path.abspath(job_path))
    job = json.load(open(job_path))
    f = lambda k: os.path.join(d, job[k])  # noqa: E731
    from pynq import Overlay  # PYNQ: programs the PL with the bitstream (+ .hwh next to it)
    t0 = time.time()
    Overlay(f("bit"))
    t_ovl = time.time() - t0
    try:
        from pynq.ps import Clocks
        fclk0 = float(Clocks.fclk0_mhz)
    except Exception as e:  # recorded, not fatal
        fclk0 = "unavailable: %s" % e
    pl = PL()
    imem, dmem, scr = hexwords(f("imem")), hexwords(f("dmem")), hexwords(f("scratch"))
    x = open(f("stream"), "rb").read()
    hop, K = job["hop"], job["K"]
    hw = hop // 4
    out = open(out_path, "a", buffering=1)
    emit = lambda o: out.write(json.dumps(o) + "\n")  # noqa: E731
    regs = dict(id=pl.rd(ID), cand=pl.rd(CAND), params=pl.rd(PARAMS))
    emit(dict(t="begin", time=time.strftime("%Y-%m-%dT%H:%M:%S%z"), host=socket.gethostname(), job=job,
              sha256={k: sha256(f(k)) for k in ("bit", "hwh", "imem", "dmem", "scratch", "stream")},
              job_sha256=sha256(job_path), overlay_s=round(t_ovl, 3), fclk0_mhz=fclk0, regs=regs, repeat=repeat, max_seconds=max_s))
    if regs["id"] != 0xF2B00100:
        emit(dict(t="end", ok=False, error="wrong PL ID %08x" % regs["id"]))
        return 1
    pl.wr(CTRL, 2); pl.wr(CTRL, 0); pl.wr(IN_DATA, 0)     # MMIO self-check: one write must be exactly one push
    mmio = dict(in_pushed=pl.rd(IN_PUSHED), in_level=pl.rd(IN_LEVEL))
    pl.wr(CTRL, 2)
    emit(dict(t="mmio_check", ok=mmio == dict(in_pushed=1, in_level=1), **mmio))
    if mmio != dict(in_pushed=1, in_level=1):
        emit(dict(t="end", ok=False, error="MMIO self-check failed: %r" % mmio))
        return 1
    t_start = time.time()
    stop, failed = False, False
    for rep in range(repeat):
        for si, (s0, n) in enumerate(job["segments"]):
            if max_s and time.time() - t_start > max_s:
                stop = True
                break
            ts = time.time()
            pl.wr(CTRL, 2)                                   # hold in reset + clear FIFOs, receipts, sticky errors
            for k, w in enumerate(imem):
                pl.wr(BOOT_ADDR, 4 * k); pl.wr(BOOT_DATA, w)
            for k, w in enumerate(dmem):
                pl.wr(BOOT_ADDR, 0x10000000 + 4 * k); pl.wr(BOOT_DATA, w)
            for k, w in enumerate(scr):
                pl.wr(BOOT_ADDR, 0x10010000 + 4 * k); pl.wr(BOOT_DATA, w)
            st = pl.rd(STAT)
            boot_ok = not (st & 0x82)
            t_boot = time.time() - ts
            pl.wr(CTRL, 1)                                   # run
            words = struct.unpack_from("<%dI" % (n * hw), x, s0 * hop)
            sent, got, crc, cur, err = 0, 0, 0, [], None
            last = time.time()
            while got < n * (K + 2):
                if sent < len(words) and pl.rd(IN_LEVEL) <= IN_DEPTH - hw:
                    for w in words[sent:sent + hw]:
                        pl.wr(IN_DATA, w)
                    sent += hw
                lv = pl.rd(OUT_LEVEL)
                for _ in range(lv):
                    stamp = pl.rd(OUT_TS); w = pl.rd(OUT_DATA)
                    crc = zlib.crc32(struct.pack("<I", w), crc)
                    got += 1
                    cur.append((stamp, w))
                    if len(cur) == K + 2:
                        emit(dict(t="hop", rep=rep, seg=si, start_hop=s0, stamp=cur[0][0],
                                  words=["%08x" % v for _, v in cur]))
                        cur = []
                if lv:
                    last = time.time()
                st = pl.rd(STAT)
                if st & 0x1:
                    err = "halted (halt_cause %d)" % ((st >> 16) & 0xFF)
                    break
                if st & 0xE0:
                    err = "sticky error status %08x" % st
                    break
                if time.time() - last > 5.0:
                    err = "no output for 5 s"
                    break
            lo = pl.rd(CYC_LO); hi = pl.rd(CYC_HI)
            wall = time.time() - ts
            emit(dict(t="seg_end", rep=rep, seg=si, start_hop=s0, hops=n, boot_ok=boot_ok, boot_s=round(t_boot, 3),
                      sent_words=sent, drained_words=got, partial=["%08x" % v for _, v in cur], host_crc="%08x" % crc,
                      hw_crc="%08x" % pl.rd(OUT_CRC), hw_count=pl.rd(OUT_COUNT), hw_consumed=pl.rd(IN_CONSUMED),
                      hw_pushed=pl.rd(IN_PUSHED), hw_cycles=(hi << 32) | lo, hw_seq_busy=pl.rd(BUSY),
                      status="%08x" % pl.rd(STAT), program_status="%08x" % pl.rd(PSTAT), wall_s=round(wall, 3),
                      error=err))
            if err:
                stop, failed = True, True
                break
        if stop:
            break
    pl.wr(CTRL, 0)
    emit(dict(t="end", ok=not failed, time_capped=stop and not failed, wall_s=round(time.time() - t_start, 1)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
